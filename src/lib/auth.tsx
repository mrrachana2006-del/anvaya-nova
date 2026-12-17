/**
 * Authentication context: session bootstrap, sign-in, sign-up and sign-out.
 *
 * The access token lives in memory + localStorage and is refreshed by `apiClient`. The user profile
 * is always re-read from `/auth/me` so a stale cached role can never grant access.
 */
import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { ApiError, SESSION_EXPIRED_EVENT, api, tokenStore } from './apiClient';
import type { SessionExpiredDetail } from './apiClient';
import { ROUTES } from '../app/paths';

export type Role = 'farmer' | 'buyer' | 'admin';

export interface AuthUser {
  id: number;
  email: string;
  phone?: string | null;
  role: Role;
  full_name: string;
  is_active: boolean;
  is_verified: boolean;
  created_at?: string | null;
}

export interface FarmerProfile {
  id: number;
  farmer_code: string;
  state?: string | null;
  district?: string | null;
  taluk?: string | null;
  village?: string | null;
  pin_code?: string | null;
  land_area_acres?: number | null;
  farming_type?: string | null;
}

export interface BuyerProfile {
  id: number;
  buyer_code: string;
  organization_name: string;
  organization_type?: string | null;
  gstin?: string | null;
  contact_person?: string | null;
  contact_phone?: string | null;
  contact_email?: string | null;
  is_approved: boolean;
  verification: string;
  rejection_reason?: string | null;
}

interface MeResponse {
  user: AuthUser;
  farmer_profile: FarmerProfile | null;
  buyer_profile: BuyerProfile | null;
  permissions: string[];
}

interface TokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: AuthUser;
}

interface AuthContextValue {
  user: AuthUser | null;
  farmerProfile: FarmerProfile | null;
  buyerProfile: BuyerProfile | null;
  permissions: string[];
  loading: boolean;
  error: string | null;
  isAuthenticated: boolean;
  can: (permission: string) => boolean;
  login: (email: string, password: string) => Promise<AuthUser>;
  registerFarmer: (payload: Record<string, unknown>) => Promise<AuthUser>;
  registerBuyer: (payload: Record<string, unknown>) => Promise<AuthUser>;
  logout: () => Promise<void>;
  refreshMe: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [farmerProfile, setFarmerProfile] = useState<FarmerProfile | null>(null);
  const [buyerProfile, setBuyerProfile] = useState<BuyerProfile | null>(null);
  const [permissions, setPermissions] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();
  const location = useLocation();

  const applySession = useCallback((me: MeResponse) => {
    setUser(me.user);
    setFarmerProfile(me.farmer_profile);
    setBuyerProfile(me.buyer_profile);
    setPermissions(me.permissions ?? []);
  }, []);

  const refreshMe = useCallback(async () => {
    if (!tokenStore.access && !tokenStore.refresh) {
      setUser(null);
      setFarmerProfile(null);
      setBuyerProfile(null);
      setPermissions([]);
      setError(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const me = await api.get<MeResponse>('/auth/me');
      applySession(me);
      setError(null);
    } catch (err) {
      if (err instanceof ApiError && err.isAuthError) {
        tokenStore.clear();
        setUser(null);
        setFarmerProfile(null);
        setBuyerProfile(null);
        setPermissions([]);
      } else {
        setError(err instanceof Error ? err.message : 'Unable to load your profile.');
      }
    } finally {
      setLoading(false);
    }
  }, [applySession]);

  useEffect(() => {
    void refreshMe();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // A rejected refresh token means the whole session is gone (replay/family revocation/expiry).
  // Clear every credential and state field atomically, then route to login with a one-shot notice.
  useEffect(() => {
    const handleSessionExpired = (event: Event) => {
      const detail = (event as CustomEvent<SessionExpiredDetail>).detail;
      tokenStore.clear();
      setUser(null);
      setFarmerProfile(null);
      setBuyerProfile(null);
      setPermissions([]);
      setError(null);
      setLoading(false);

      const path = location.pathname;
      const isPublic =
        path === ROUTES.login || path === ROUTES.register || path === ROUTES.registerBuyer;
      navigate(ROUTES.login, {
        replace: true,
        state: {
          from: isPublic ? undefined : `${path}${location.search}`,
          sessionExpired: true,
          reason: detail?.reason,
        },
      });
    };

    window.addEventListener(SESSION_EXPIRED_EVENT, handleSessionExpired);
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, handleSessionExpired);
  }, [navigate, location.pathname, location.search]);

  const adopt = useCallback(
    async (tokens: TokenResponse) => {
      tokenStore.set(tokens.access_token, tokens.refresh_token);
      await refreshMe();
      return tokens.user;
    },
    [refreshMe],
  );

  const login = useCallback(
    async (email: string, password: string) => {
      const tokens = await api.post<TokenResponse>(
        '/auth/login',
        { email, password },
        { auth: false },
      );
      return adopt(tokens);
    },
    [adopt],
  );

  const registerFarmer = useCallback(
    async (payload: Record<string, unknown>) => {
      const tokens = await api.post<TokenResponse>('/auth/register/farmer', payload, {
        auth: false,
      });
      return adopt(tokens);
    },
    [adopt],
  );

  const registerBuyer = useCallback(
    async (payload: Record<string, unknown>) => {
      const tokens = await api.post<TokenResponse>('/auth/register/buyer', payload, {
        auth: false,
      });
      return adopt(tokens);
    },
    [adopt],
  );

  const logout = useCallback(async () => {
    const refresh = tokenStore.refresh;
    try {
      await api.post('/auth/logout', refresh ? { refresh_token: refresh } : undefined);
    } catch {
      /* even if the call fails, clear locally */
    } finally {
      tokenStore.clear();
      setUser(null);
      setFarmerProfile(null);
      setBuyerProfile(null);
      setPermissions([]);
      setError(null);
    }
  }, []);

  // Memoize the `can` function separately so it doesn't recreate on every render
  const can = useCallback(
    (permission: string) => permissions.includes(permission),
    [permissions],
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      farmerProfile,
      buyerProfile,
      permissions,
      loading,
      error,
      isAuthenticated: Boolean(user),
      can,
      login,
      registerFarmer,
      registerBuyer,
      logout,
      refreshMe,
    }),
    [
      user,
      farmerProfile,
      buyerProfile,
      permissions,
      loading,
      error,
      can,
      login,
      registerFarmer,
      registerBuyer,
      logout,
      refreshMe,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used inside an <AuthProvider>.');
  }
  return context;
}
