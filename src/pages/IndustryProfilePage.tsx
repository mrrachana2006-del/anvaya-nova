import React, { useCallback, useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { ArrowLeft, Building2, MapPin, RefreshCw } from 'lucide-react';
import {
  ContactDetails,
  Industry,
  categoryLabel,
  formatDistance,
  formatPricePerKg,
  formatQuantityRange,
  formatValidity,
  gradeList,
  isVerified,
  verificationLabel,
  verificationTone,
  workflowStateLabel,
  workflowStateTone,
} from '../lib/industries';
import {
  getIndustry,
  getIndustryContact,
  reinstateIndustry,
  submitIndustryForReview,
  suspendIndustry,
} from '../services/industriesApi';
import { getCrops, CropSummary } from '../services/api';
import { useAuth } from '../lib/auth';
import { Modal } from '../components/common/Modal';
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  Field,
  LoadingState,
  Notice,
  PageHeader,
  ProvenanceBadge,
  SectionCard,
  StatusBadge,
  Textarea,
} from '../components/ui';
import { ROUTES } from '../app/paths';

function workflowTone(state: string): 'success' | 'warning' | 'danger' | 'info' | 'neutral' {
  switch (state) {
    case 'verified':
      return 'success';
    case 'suspended':
      return 'danger';
    case 'rejected':
      return 'danger';
    case 'under_review':
    case 'registered':
      return 'warning';
    default:
      return 'neutral';
  }
}

function verificationToneFn(v: string): 'success' | 'warning' | 'danger' | 'info' | 'neutral' {
  switch (v) {
    case 'verified':
      return 'success';
    case 'pending':
      return 'warning';
    case 'rejected':
      return 'danger';
    default:
      return 'neutral';
  }
}

const Row: React.FC<{ label: string; value: React.ReactNode }> = ({ label, value }) => (
  <div className="flex flex-col gap-0.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2">
    <span className="text-[10px] font-extrabold uppercase tracking-wider text-slate-500">{label}</span>
    <span className="text-[12px] font-semibold text-slate-900">{value}</span>
  </div>
);

export const IndustryProfilePage: React.FC = () => {
  const { industryId } = useParams<{ industryId: string }>();
  const navigate = useNavigate();
  const { user } = useAuth();
  const [industry, setIndustry] = useState<Industry | null>(null);
  const [contact, setContact] = useState<ContactDetails | null>(null);
  const [crops, setCrops] = useState<CropSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [acting, setActing] = useState(false);
  const [suspendOpen, setSuspendOpen] = useState(false);
  const [suspendReason, setSuspendReason] = useState('');

  const load = useCallback(async () => {
    const id = Number(industryId);
    if (!Number.isFinite(id)) {
      setError('Invalid industry reference.');
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [record, details] = await Promise.all([
        getIndustry(id),
        getIndustryContact(id).catch(() => null),
      ]);
      setIndustry(record);
      setContact(details);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load this industry.');
    } finally {
      setLoading(false);
    }
  }, [industryId]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    getCrops()
      .then((response) => setCrops(response.crops ?? []))
      .catch(() => setCrops([]));
  }, []);

  const cropLabel = (cropId: string) =>
    crops.find((crop) => crop.crop_id === cropId)?.common_name ?? cropId;

  const runAction = async (action: () => Promise<unknown>) => {
    setActing(true);
    setActionError(null);
    try {
      await action();
      await load();
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'The action could not be completed.');
    } finally {
      setActing(false);
    }
  };

  const approveAction =
    user?.role === 'admin' && industry ? (
      <>
        {industry.workflow_state === 'registered' && (
          <Button
            variant="outline"
            loading={acting}
            onClick={() => void runAction(() => submitIndustryForReview(industry.id))}
          >
            Start review
          </Button>
        )}
        {industry.workflow_state === 'verified' && (
          <Button variant="danger" loading={acting} onClick={() => setSuspendOpen(true)}>
            Suspend industry
          </Button>
        )}
        {industry.workflow_state === 'suspended' && (
          <Button
            variant="outline"
            loading={acting}
            onClick={() =>
              void runAction(() =>
                reinstateIndustry(
                  industry.id,
                  'Suspension lifted by administrator; re-verification required.',
                ),
              )
            }
          >
            Reinstate for review
          </Button>
        )}
      </>
    ) : null;

  if (loading) {
    return <LoadingState label="Loading industry profile…" />;
  }

  if (error || !industry) {
    return (
      <div className="space-y-4">
        <Button variant="outline" icon={<ArrowLeft className="h-3.5 w-3.5" />} onClick={() => navigate(ROUTES.industryConnect)}>
          Back to directory
        </Button>
        <ErrorState title="Industry unavailable" message={error ?? 'Industry not found.'} onRetry={() => void load()} />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <Button variant="ghost" size="sm" icon={<ArrowLeft className="h-3.5 w-3.5" />} onClick={() => navigate(ROUTES.industryConnect)}>
        Back to directory
      </Button>

      <PageHeader
        eyebrow={categoryLabel(industry.category)}
        title={industry.industry_name}
        icon={<Building2 className="h-6 w-6" />}
        subtitle={industry.description ?? 'This facility has not published a description.'}
        actions={
          <>
            {approveAction}
            <Button variant="outline" icon={<RefreshCw className="h-3.5 w-3.5" />} onClick={() => void load()}>
              Refresh
            </Button>
          </>
        }
        meta={
          <>
            <StatusBadge tone={workflowTone(industry.workflow_state)} size="sm">
              {workflowStateLabel(industry.workflow_state)}
            </StatusBadge>
            <StatusBadge tone={verificationToneFn(industry.verification)} size="sm">
              {verificationLabel(industry.verification)}
            </StatusBadge>
            {industry.is_demonstration && (
              <StatusBadge tone="warning" size="sm">Demonstration record — not a real facility</StatusBadge>
            )}
            <ProvenanceBadge provenance="DEMONSTRATION" size="sm" label={industry.data_origin} />
          </>
        }
      />

      {actionError && <Notice tone="warning">{actionError}</Notice>}
      {industry.verification_note && (
        <Notice tone={industry.workflow_state === 'rejected' || industry.workflow_state === 'suspended' ? 'warning' : 'info'}>
          Review note: {industry.verification_note}
        </Notice>
      )}

      <div className="grid gap-4 lg:grid-cols-3">
        <SectionCard
          title="Facility details"
          subtitle="Published by the buyer organisation."
          icon={<MapPin className="h-5 w-5" />}
          className="lg:col-span-2"
        >
          <div className="grid gap-2 sm:grid-cols-2">
            <Row label="Address" value={industry.address_line ?? 'Not published'} />
            <Row label="City" value={industry.city ?? 'Not published'} />
            <Row label="District" value={industry.district ?? 'Not published'} />
            <Row label="State" value={industry.state ?? 'Not published'} />
            <Row
              label="Coordinates"
              value={
                industry.latitude != null && industry.longitude != null
                  ? `${industry.latitude}, ${industry.longitude}`
                  : 'Not published'
              }
            />
            <Row
              label="Annual capacity"
              value={industry.annual_capacity_mt != null ? `${industry.annual_capacity_mt} MT` : 'Not published'}
            />
            <Row label="Capacity detail" value={industry.processing_capacity_note ?? 'Not published'} />
            <Row
              label="Supported commodities"
              value={
                industry.supported_commodities.length
                  ? industry.supported_commodities.map(cropLabel).join(', ')
                  : 'Not published'
              }
            />
            <Row label="Processing purpose" value={industry.processing_purpose ?? 'Not published'} />
            <Row label="Acceptable defects" value={industry.acceptable_defects ?? 'Not published'} />
            <Row
              label="Pickup"
              value={industry.pickup_available == null ? 'Not specified' : industry.pickup_available ? 'Available' : 'Not available'}
            />
            <Row label="Last updated" value={new Date(industry.updated_at).toLocaleString()} />
          </div>
        </SectionCard>

        <Card>
          <h2 className="text-sm font-extrabold text-slate-900">Contact</h2>
          {isVerified(industry) ? (
            <div className="mt-3 space-y-2 text-[12px] text-slate-600">
              {contact?.contact_person && <p>Contact person: {contact.contact_person}</p>}
              {contact?.contact_phone && <p>Phone: {contact.contact_phone}</p>}
              {contact?.contact_email && <p>Email: {contact.contact_email}</p>}
              {contact?.website && <p>Website: {contact.website}</p>}
              {!contact?.contact_phone && !contact?.contact_email && !contact?.website && (
                <p className="text-slate-400">No contact details published.</p>
              )}
            </div>
          ) : (
            <p className="mt-3 text-[12px] leading-relaxed text-amber-700">
              {contact?.note ??
                'Contact details are withheld until an administrator verifies this industry.'}
            </p>
          )}
          <p className="mt-4 text-[10.5px] italic text-slate-500">
            A directory entry is a published sourcing requirement. It is not an offer, contract or guarantee of purchase.
          </p>
        </Card>
      </div>

      <SectionCard
        title="Procurement requirements"
        subtitle="Active requirements published by this facility."
        icon={<Building2 className="h-5 w-5" />}
      >
        {industry.requirements.length === 0 ? (
          <EmptyState
            title="No active requirement"
            message="This facility has not published a procurement requirement, so no match can be evaluated against it."
            icon={<Building2 className="h-6 w-6" />}
          />
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {industry.requirements.map((requirement) => (
              <Card key={requirement.id} className="border-slate-200">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-sm font-extrabold text-slate-900">{cropLabel(requirement.crop_id)}</p>
                    <p className="text-[11px] text-slate-500">{requirement.variety ?? 'Any variety'}</p>
                  </div>
                  <StatusBadge tone={requirement.is_currently_valid ? 'success' : 'neutral'} size="xs">
                    {requirement.is_currently_valid ? 'Live' : 'Not currently valid'}
                  </StatusBadge>
                </div>
                <div className="mt-3 grid gap-2 text-[11.5px] text-slate-600 sm:grid-cols-2">
                  <Row label="Grades" value={gradeList(requirement.required_grades).join(' / ') || 'Not specified'} />
                  <Row label="Freshness" value={requirement.min_freshness_pct != null ? `≥ ${requirement.min_freshness_pct}%` : 'Not specified'} />
                  <Row label="Quantity" value={formatQuantityRange(requirement.min_quantity_kg, requirement.max_quantity_kg)} />
                  <Row label="Offered price" value={formatPricePerKg(requirement.offered_price_per_kg)} />
                  <Row label="Distance" value={formatDistance(requirement.max_distance_km)} />
                  <Row label="Validity" value={formatValidity(requirement.valid_from, requirement.valid_to)} />
                </div>
              </Card>
            ))}
          </div>
        )}
      </SectionCard>

      <Modal
        isOpen={suspendOpen}
        onClose={() => setSuspendOpen(false)}
        title="Suspend industry"
        subtitle={industry.industry_name}
        maxWidth="max-w-xl"
      >
        <div className="space-y-3 px-6 py-4">
          <Notice tone="warning">
            A suspended industry cannot publish new procurement requirements and is not shown as a
            verified buyer. The suspension reason is stored in the approval history.
          </Notice>
          <Field label="Suspension reason" required>
            <Textarea
              rows={3}
              value={suspendReason}
              onChange={(event) => setSuspendReason(event.target.value)}
            />
          </Field>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="outline" onClick={() => setSuspendOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="danger"
              loading={acting}
              disabled={!suspendReason.trim()}
              onClick={() =>
                void runAction(async () => {
                  await suspendIndustry(industry.id, suspendReason.trim());
                  setSuspendOpen(false);
                  setSuspendReason('');
                })
              }
            >
              Suspend industry
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
};
