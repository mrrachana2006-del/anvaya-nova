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
  SectionCard,
  Textarea,
} from '../components/ui';
import { ROUTES } from '../app/paths';

const STATUS_CLASSES: Record<string, string> = {
  success: 'bg-[#DCFCE7] text-[#15803D] border-[#C2ECCF]',
  warning: 'bg-[#FEF3C7] text-[#92400E] border-[#FDE68A]',
  danger: 'bg-[#FEE2E2] text-[#B91C1C] border-[#FECACA]',
  neutral: 'bg-[#F3F4F6] text-[#4B5563] border-[#E5E7EB]',
};

const Chip: React.FC<{ tone: string; children: React.ReactNode }> = ({ tone, children }) => (
  <span
    className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-bold ${
      STATUS_CLASSES[tone] ?? STATUS_CLASSES.neutral
    }`}
  >
    {children}
  </span>
);

const Row: React.FC<{ label: string; value: React.ReactNode }> = ({ label, value }) => (
  <div className="flex flex-col gap-0.5 rounded-xl border border-[#EEF5F0] bg-[#FAFCFB] px-3 py-2">
    <span className="text-[10px] font-extrabold uppercase tracking-wider text-[#64806F]">{label}</span>
    <span className="text-[12px] font-semibold text-[#204836]">{value}</span>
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
            <Chip tone={workflowStateTone(industry.workflow_state)}>
              {workflowStateLabel(industry.workflow_state)}
            </Chip>
            <Chip tone={verificationTone(industry.verification)}>{verificationLabel(industry.verification)}</Chip>
            {industry.is_demonstration && <Chip tone="warning">Demonstration record — not a real facility</Chip>}
            <Chip tone="neutral">{industry.data_origin}</Chip>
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
          <h2 className="text-sm font-extrabold text-[#0B3D23]">Contact</h2>
          {isVerified(industry) ? (
            <div className="mt-3 space-y-2 text-[12px] text-[#3D6450]">
              {contact?.contact_person && <p>Contact person: {contact.contact_person}</p>}
              {contact?.contact_phone && <p>Phone: {contact.contact_phone}</p>}
              {contact?.contact_email && <p>Email: {contact.contact_email}</p>}
              {contact?.website && <p>Website: {contact.website}</p>}
              {!contact?.contact_phone && !contact?.contact_email && !contact?.website && (
                <p className="text-[#7C9588]">No contact details published.</p>
              )}
            </div>
          ) : (
            <p className="mt-3 text-[12px] leading-relaxed text-[#92400E]">
              {contact?.note ??
                'Contact details are withheld until an administrator verifies this industry.'}
            </p>
          )}
          <p className="mt-4 text-[10.5px] italic text-[#64806F]">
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
              <Card key={requirement.id} className="border-[#DFEBE3]">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-sm font-extrabold text-[#0B3D23]">{cropLabel(requirement.crop_id)}</p>
                    <p className="text-[11px] text-[#64806F]">{requirement.variety ?? 'Any variety'}</p>
                  </div>
                  <Chip tone={requirement.is_currently_valid ? 'success' : 'neutral'}>
                    {requirement.is_currently_valid ? 'Live' : 'Not currently valid'}
                  </Chip>
                </div>
                <div className="mt-3 grid gap-2 text-[11.5px] text-[#3D6450] sm:grid-cols-2">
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
