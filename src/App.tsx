import React from 'react';
import { BrowserRouter } from 'react-router-dom';
import { AuthProvider } from './lib/auth';
import { ToastProvider } from './lib/toast';
import { LotProvider } from './app/LotContext';
import { AppRouter } from './app/AppRouter';

/**
 * Application composition root.
 *
 * Provider order matters: toasts and auth are available to every route; the lot context sits inside
 * the router consumer tree so the shell can read it.
 */
export function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <AuthProvider>
          <LotProvider>
            <AppRouter />
          </LotProvider>
        </AuthProvider>
      </ToastProvider>
    </BrowserRouter>
  );
}

export default App;
