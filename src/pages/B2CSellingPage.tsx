import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  BadgeIndianRupee,
  Calculator,
  CircleDollarSign,
  Info,
  Package,
  ReceiptText,
  RefreshCw,
  ShoppingBasket,
  Sprout,
  TrendingDown,
  TrendingUp,
  Truck,
} from 'lucide-react';
import { ROUTES } from '../app/paths';
import {
  CHANNEL_OPTIONS,
  CatalogueEntry,
  Estimate,
  RetailChannel,
  channelLabel,
  formatKg,
  formatMoney,
  formatPercent,
  formatPricePerKg,
  netReturnLabel,
  netReturnTone,
  referenceLine,
  usesVerifiedReference,
} from '../lib/b2c';
import {
  estimatePlan,
  getCatalogue,
  getChannels,
  savePlan,
} from '../services/b2cApi';
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  Field,
  Input,
  LoadingState,
  Notice,
  PageHeader,
  ProvenanceBadge,
  SectionCard,
  Select,
  SourceLine,
  StatCard,
  Textarea,
} from '../components/ui';

/**
 * B2C direct selling (Phase C).
 *
 * The page never shows a retail price it did not receive: the figure is either a cited
 * reference recorded by an administrator or the farmer's own typed observation. Every
 * money projection is labelled ESTIMATE and carries its assumptions.
 */
interface PlanFormState {
  channel: string;
  quantity: string;
  manualPrice: string;
  referenceId: string;
  wastage: string;
  packagingType: string;
  packagingCost: string;
  transport: string;
  marketing: string;
  labour: string;
  other: string;
  commission: string;
  notes: string;
}

const EMPTY_FORM: PlanFormState = {
  channel: 'direct_consumer',
  quantity: '',
  manualPrice: '',
  referenceId: '',
  wastage: '',
  packagingType: '',
  packagingCost: '',
  transport: '',
  marketing: '',
  labour: '',
  other: '',
  commission: '',
  notes: '',
};

const errorMessage = (error: unknown): string => {
  if (error instanceof Error && error.message) return error.message;
  return 'The request could not be completed.';
};

const numberOrNull = (value: string): number | null => {
  const trimmed = value.trim();
  if (!trimmed) return null;
  const parsed = Number(trimmed);
  return Number.isFinite(parsed) ? parsed : null;
};

const numberOrZero = (value: string): number => numberOrNull(value) ?? 0;

const hydrateForm = (entry: CatalogueEntry | undefined): PlanFormState => {
  if (!entry) return EMPTY_FORM;
  const plan = entry.plan;
  return {
    channel: plan?.channel ?? 'direct_consumer',
    quantity: plan?.selling_quantity_kg != null ? String(plan.selling_quantity_kg) : '',
    manualPrice:
      plan?.expected_retail_price_per_kg != null ? String(plan.expected_retail_price_per_kg) : '',
    referenceId: plan?.retail_price_reference_id != null ? String(plan.retail_price_reference_id) : '',
    wastage: plan?.wastage_pct != null ? String(plan.wastage_pct) : '',
    packagingType: plan?.packaging_type ?? '',
    packagingCost: plan?.packaging_cost_per_kg != null ? String(plan.packaging_cost_per_kg) : '',
    transport: plan?.transport_cost_total != null ? String(plan.transport_cost_total) : '',
    marketing: plan?.marketing_cost_total != null ? String(plan.marketing_cost_total) : '',
    labour: plan?.labour_cost_total != null ? String(plan.labour_cost_total) : '',
    other: plan?.other_cost_total != null ? String(plan.other_cost_total) : '',
    commission: plan?.commission_pct != null ? String(plan.commission_pct) : '',
    notes: plan?.notes ?? '',
  };
};

const listingLabel = (entry: CatalogueEntry): string => {
  const crop = entry.crop_name ?? entry.crop_id;
  const grade = entry.grade ? ` · Grade ${entry.grade}` : '';
  return `${crop}${grade} · ${entry.listing_code} · ${formatKg(entry.quantity_kg)}`;
};

export const B2CSellingPage: React.FC = () => {
  const navigate = useNavigate();

  const [entries, setEntries] = useState<CatalogueEntry[]>([]);
  const [channels, setChannels] = useState<RetailChannel[]>([]);
  const [catalogueNote, setCatalogueNote] = useState<string | null>(null);
  const [catalogueTotal, setCatalogueTotal] = useState(0);
  const [cataloguePage, setCataloguePage] = useState(1);
  const [loadingMore, setLoadingMore] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [form, setForm] = useState<PlanFormState>(EMPTY_FORM);
  const [formError, setFormError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [status, setStatus] = useState<{ kind: 'success' | 'error'; text: string } | null>(null);
  const [result, setResult] = useState<Estimate | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [catalogue, channelList] = await Promise.all([
        getCatalogue({ page: 1, page_size: 50 }),
        getChannels(),
      ]);
      setEntries(catalogue.items);
      setCatalogueNote(catalogue.note);
      setCatalogueTotal(catalogue.total);
      setCataloguePage(catalogue.page);
      setChannels(channelList.items);
      setSelectedId((current) => {
        if (current != null && catalogue.items.some((item) => item.listing_id === current)) {
          return current;
        }
        const preferred =
          catalogue.items.find((item) => item.status === 'active') ?? catalogue.items[0];
        return preferred ? preferred.listing_id : null;
      });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  const loadMore = async () => {
    setLoadingMore(true);
    try {
      const next = await getCatalogue({ page: cataloguePage + 1, page_size: 50 });
      setEntries((previous) => [...previous, ...next.items]);
      setCataloguePage(next.page);
      setCatalogueTotal(next.total);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoadingMore(false);
    }
  };

  useEffect(() => {
    void load();
  }, [load]);

  const selected = useMemo(
    () => entries.find((entry) => entry.listing_id === selectedId),
    [entries, selectedId],
  );

  useEffect(() => {
    setForm(hydrateForm(selected));
    setResult(null);
    setFormError(null);
    setStatus(null);
  }, [selected]);

  const update = (key: keyof PlanFormState, value: string) => {
    setForm((previous) => ({ ...previous, [key]: value }));
    setStatus(null);
  };

  const selectedChannel = channels.find((channel) => channel.value === form.channel);
  const references = selected?.references ?? [];
  const hasReference = Boolean(form.referenceId);
  const hasManualPrice = form.manualPrice.trim().length > 0;

  const calculate = async () => {
    if (!selected) return;
    if (!hasReference && !hasManualPrice) {
      setFormError(
        'Select a verified reference or enter your own observed retail price before calculating. The platform does not supply a price.',
      );
      return;
    }
    setFormError(null);
    setSaving(true);
    try {
      const payload = {
        channel: form.channel,
        selling_quantity_kg: numberOrNull(form.quantity),
        expected_retail_price_per_kg: hasReference ? null : numberOrNull(form.manualPrice),
        retail_price_reference_id: hasReference ? Number(form.referenceId) : null,
        wastage_pct: numberOrZero(form.wastage),
        packaging_type: form.packagingType.trim() || null,
        packaging_cost_per_kg: numberOrZero(form.packagingCost),
        transport_cost_total: numberOrZero(form.transport),
        marketing_cost_total: numberOrZero(form.marketing),
        labour_cost_total: numberOrZero(form.labour),
        other_cost_total: numberOrZero(form.other),
        commission_pct: numberOrZero(form.commission),
        notes: form.notes.trim() || null,
      };
      const savedPlan = await savePlan(selected.listing_id, payload);
      setEntries((previous) =>
        previous.map((entry) =>
          entry.listing_id === selected.listing_id ? { ...entry, plan: savedPlan } : entry,
        ),
      );
      const estimate = await estimatePlan(selected.listing_id, {});
      setResult(estimate);
      setStatus({
        kind: 'success',
        text: 'Inputs saved for this lot. The breakdown below was recomputed from the saved values.',
      });
    } catch (err) {
      setFormError(errorMessage(err));
      setResult(null);
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="space-y-6">
        <PageHeader
          eyebrow="B2C selling"
          title="Sell direct"
          subtitle="Plan a direct sale of one produce lot and see an honest cost breakdown."
          icon={<ShoppingBasket className="h-6 w-6" aria-hidden />}
        />
        <LoadingState label="Loading your produce catalogue" />
      </div>
    );
  }

  if (error) {
    return (
      <div className="space-y-6">
        <PageHeader
          eyebrow="B2C selling"
          title="Sell direct"
          subtitle="Plan a direct sale of one produce lot and see an honest cost breakdown."
          icon={<ShoppingBasket className="h-6 w-6" aria-hidden />}
        />
        <ErrorState message={error} onRetry={() => void load()} />
      </div>
    );
  }

  if (entries.length === 0) {
    return (
      <div className="space-y-6">
        <PageHeader
          eyebrow="B2C selling"
          title="Sell direct"
          subtitle="Plan a direct sale of one produce lot and see an honest cost breakdown."
          icon={<ShoppingBasket className="h-6 w-6" aria-hidden />}
        />
        <EmptyState
          icon={<Sprout className="h-6 w-6" aria-hidden />}
          title="No produce lot to plan yet"
          message={
            catalogueNote ??
            'Create a produce listing first. A direct-selling plan is always attached to one lot.'
          }
          action={
            <Button onClick={() => navigate(ROUTES.farmerListings)}>Go to my produce listings</Button>
          }
        />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="B2C selling"
        title="Sell direct"
        subtitle="Plan a direct sale of one produce lot. Prices come only from a cited reference or from your own observation; the platform never invents one."
        icon={<ShoppingBasket className="h-6 w-6" aria-hidden />}
        actions={
          <Button variant="secondary" onClick={() => void load()} disabled={saving}>
            <RefreshCw className="h-4 w-4" aria-hidden />
            Refresh
          </Button>
        }
        meta={<ProvenanceBadge provenance="ESTIMATE" label="All figures are estimates" />}
      />

      <div className="grid gap-5 lg:grid-cols-3">
        <div className="space-y-5 lg:col-span-2">
          <SectionCard
            title="Select a produce lot"
            subtitle="Only your own listings appear here."
            icon={<Package className="h-5 w-5" aria-hidden />}
          >
            <div className="space-y-4">
              <Field label="Produce lot" htmlFor="b2c-listing">
                <Select
                  id="b2c-listing"
                  value={selectedId != null ? String(selectedId) : ''}
                  onChange={(event) => setSelectedId(Number(event.target.value))}
                  options={entries.map((entry) => ({
                    value: String(entry.listing_id),
                    label: listingLabel(entry),
                  }))}
                />
              </Field>

              {entries.length < catalogueTotal && (
                <button
                  type="button"
                  onClick={() => void loadMore()}
                  disabled={loadingMore}
                  className="text-xs font-bold text-[#0D6F39] underline-offset-2 hover:underline disabled:opacity-50"
                >
                  {loadingMore
                    ? 'Loading more lots…'
                    : `Load more lots (${entries.length} of ${catalogueTotal})`}
                </button>
              )}

              {selected && (
                <div className="grid gap-3 sm:grid-cols-3">
                  <div className="rounded-xl border border-[#E4EFE8] bg-[#F7FAF8] p-3">
                    <p className="text-[10px] font-bold uppercase tracking-wider text-[#5B7C6B]">
                      Quantity on listing
                    </p>
                    <p className="mt-1 text-sm font-extrabold text-[#0B3D23]">
                      {formatKg(selected.quantity_kg)}
                    </p>
                  </div>
                  <div className="rounded-xl border border-[#E4EFE8] bg-[#F7FAF8] p-3">
                    <p className="text-[10px] font-bold uppercase tracking-wider text-[#5B7C6B]">
                      Freshness
                    </p>
                    <p className="mt-1 text-sm font-extrabold text-[#0B3D23]">
                      {selected.freshness_label ??
                        (selected.freshness_score != null
                          ? `${selected.freshness_score}%`
                          : 'Not measured')}
                    </p>
                  </div>
                  <div className="rounded-xl border border-[#E4EFE8] bg-[#F7FAF8] p-3">
                    <p className="text-[10px] font-bold uppercase tracking-wider text-[#5B7C6B]">
                      Your asking price
                    </p>
                    <p className="mt-1 text-sm font-extrabold text-[#0B3D23]">
                      {formatPricePerKg(selected.asking_price_per_kg)}
                    </p>
                  </div>
                </div>
              )}

              {selected?.status !== 'active' && (
                <Notice tone="neutral" title={`This lot is marked ${selected?.status ?? 'inactive'}`}>
                  You can still plan a direct sale, but the lot is not currently active in the
                  marketplace.
                </Notice>
              )}
            </div>
          </SectionCard>

          <SectionCard
            title="Retail price for this lot"
            subtitle="Choose one source of truth. The two options cannot be combined."
            icon={<BadgeIndianRupee className="h-5 w-5" aria-hidden />}
          >
            <div className="space-y-4">
              <Field
                label="Verified retail reference"
                htmlFor="b2c-reference"
                hint={
                  references.length === 0
                    ? 'No cited reference exists for this crop. Enquiries are honest about that rather than showing a made-up number.'
                    : 'Recorded by an administrator with a named source and observation date.'
                }
              >
                <Select
                  id="b2c-reference"
                  value={form.referenceId}
                  onChange={(event) =>
                    setForm((previous) => ({
                      ...previous,
                      referenceId: event.target.value,
                      manualPrice: event.target.value ? '' : previous.manualPrice,
                    }))
                  }
                  options={[
                    { value: '', label: 'No verified reference — I will enter my own price' },
                    ...references.map((reference) => ({
                      value: String(reference.id),
                      label: `${formatPricePerKg(reference.price_per_kg, reference.currency)} · ${
                        reference.source_name
                      } · ${reference.observed_on}`,
                    })),
                  ]}
                />
              </Field>

              {references.length > 0 && (
                <ul className="space-y-2">
                  {references.map((reference) => (
                    <li
                      key={reference.id}
                      className="flex flex-wrap items-start justify-between gap-3 rounded-xl border border-[#E4EFE8] bg-white p-3"
                    >
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-sm font-extrabold text-[#0B3D23]">
                            {formatPricePerKg(reference.price_per_kg, reference.currency)}
                          </span>
                          <ProvenanceBadge provenance="VERIFIED" label="Cited reference" />
                          <span className="text-[10.5px] font-bold text-[#5B7C6B]">
                            {channelLabel(reference.channel)}
                          </span>
                        </div>
                        <SourceLine source={referenceLine(reference)} />
                      </div>
                      <Button
                        variant="secondary"
                        onClick={() =>
                          setForm((previous) => ({
                            ...previous,
                            referenceId: String(reference.id),
                            manualPrice: '',
                          }))
                        }
                      >
                        Use this price
                      </Button>
                    </li>
                  ))}
                </ul>
              )}

              {references.length === 0 && (
                <Notice tone="warning" title="No verified retail price reference">
                  {selected?.note ??
                    'The platform does not generate or estimate retail prices. Enter your own observed price below; it will be labelled as your input.'}
                </Notice>
              )}

              <div className="grid gap-4 sm:grid-cols-2">
                <Field
                  label="Or enter your own observed retail price (₹/kg)"
                  htmlFor="b2c-manual-price"
                  hint="This is your observation, not a platform-verified price."
                >
                  <Input
                    id="b2c-manual-price"
                    type="number"
                    min="0"
                    step="0.01"
                    inputMode="decimal"
                    placeholder="e.g. 40"
                    value={form.manualPrice}
                    disabled={hasReference}
                    onChange={(event) =>
                      setForm((previous) => ({
                        ...previous,
                        manualPrice: event.target.value,
                        referenceId: event.target.value ? '' : previous.referenceId,
                      }))
                    }
                  />
                </Field>
                <div className="flex items-end">
                  <div className="w-full rounded-xl border border-[#E4EFE8] bg-[#F7FAF8] p-3">
                    <p className="text-[10px] font-bold uppercase tracking-wider text-[#5B7C6B]">
                      Price source
                    </p>
                    <p className="mt-1 text-sm font-extrabold text-[#0B3D23]">
                      {hasReference
                        ? 'Verified reference (cited source and date)'
                        : hasManualPrice
                          ? 'Your own input (not platform-verified)'
                          : 'Not selected'}
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </SectionCard>

          <SectionCard
            title="Selling channel and costs"
            subtitle="Only what you enter is used. Nothing is fetched or assumed."
            icon={<Truck className="h-5 w-5" aria-hidden />}
          >
            <div className="space-y-5">
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Channel" htmlFor="b2c-channel">
                  <Select
                    id="b2c-channel"
                    value={form.channel}
                    onChange={(event) => update('channel', event.target.value)}
                    options={CHANNEL_OPTIONS}
                  />
                </Field>
                <Field
                  label="Quantity to sell (kg)"
                  htmlFor="b2c-quantity"
                  hint="Leave blank to use the full listing quantity."
                >
                  <Input
                    id="b2c-quantity"
                    type="number"
                    min="0"
                    step="0.01"
                    inputMode="decimal"
                    placeholder={selected ? String(selected.quantity_kg) : 'Full listing'}
                    value={form.quantity}
                    onChange={(event) => update('quantity', event.target.value)}
                  />
                </Field>
              </div>

              {selectedChannel && (
                <p className="rounded-xl border border-[#E4EFE8] bg-[#F7FAF8] p-3 text-[11.5px] leading-relaxed text-[#4E7360]">
                  <strong className="text-[#204836]">{selectedChannel.label}:</strong>{' '}
                  {selectedChannel.description} Typical buyer: {selectedChannel.typical_buyer}.
                </p>
              )}

              <div className="grid gap-4 sm:grid-cols-3">
                <Field
                  label="Wastage (%)"
                  htmlFor="b2c-wastage"
                  hint="Share of the lot that cannot be sold."
                >
                  <Input
                    id="b2c-wastage"
                    type="number"
                    min="0"
                    max="99"
                    step="0.1"
                    inputMode="decimal"
                    placeholder="0"
                    value={form.wastage}
                    onChange={(event) => update('wastage', event.target.value)}
                  />
                </Field>
                <Field label="Packaging type" htmlFor="b2c-packaging-type">
                  <Input
                    id="b2c-packaging-type"
                    placeholder="e.g. 1 kg pouches"
                    value={form.packagingType}
                    onChange={(event) => update('packagingType', event.target.value)}
                  />
                </Field>
                <Field
                  label="Packaging cost (₹/kg)"
                  htmlFor="b2c-packaging-cost"
                  hint="Charged on the sellable quantity."
                >
                  <Input
                    id="b2c-packaging-cost"
                    type="number"
                    min="0"
                    step="0.01"
                    inputMode="decimal"
                    placeholder="0"
                    value={form.packagingCost}
                    onChange={(event) => update('packagingCost', event.target.value)}
                  />
                </Field>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Transport cost for the lot (₹)" htmlFor="b2c-transport">
                  <Input
                    id="b2c-transport"
                    type="number"
                    min="0"
                    step="0.01"
                    inputMode="decimal"
                    placeholder="0"
                    value={form.transport}
                    onChange={(event) => update('transport', event.target.value)}
                  />
                </Field>
                <Field label="Marketing cost for the lot (₹)" htmlFor="b2c-marketing">
                  <Input
                    id="b2c-marketing"
                    type="number"
                    min="0"
                    step="0.01"
                    inputMode="decimal"
                    placeholder="0"
                    value={form.marketing}
                    onChange={(event) => update('marketing', event.target.value)}
                  />
                </Field>
                <Field label="Labour cost for the lot (₹)" htmlFor="b2c-labour">
                  <Input
                    id="b2c-labour"
                    type="number"
                    min="0"
                    step="0.01"
                    inputMode="decimal"
                    placeholder="0"
                    value={form.labour}
                    onChange={(event) => update('labour', event.target.value)}
                  />
                </Field>
                <Field label="Other costs for the lot (₹)" htmlFor="b2c-other">
                  <Input
                    id="b2c-other"
                    type="number"
                    min="0"
                    step="0.01"
                    inputMode="decimal"
                    placeholder="0"
                    value={form.other}
                    onChange={(event) => update('other', event.target.value)}
                  />
                </Field>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <Field
                  label="Commission (%)"
                  htmlFor="b2c-commission"
                  hint="Charged on gross revenue. Leave blank if none."
                >
                  <Input
                    id="b2c-commission"
                    type="number"
                    min="0"
                    max="99"
                    step="0.01"
                    inputMode="decimal"
                    placeholder="0"
                    value={form.commission}
                    onChange={(event) => update('commission', event.target.value)}
                  />
                </Field>
                <Field label="Notes (optional)" htmlFor="b2c-notes">
                  <Textarea
                    id="b2c-notes"
                    rows={2}
                    placeholder="Anything you want to remember about this plan"
                    value={form.notes}
                    onChange={(event) => update('notes', event.target.value)}
                  />
                </Field>
              </div>

              {formError && (
                <Notice tone="warning" title="Cannot calculate yet">
                  {formError}
                </Notice>
              )}
              {status && (
                <Notice tone={status.kind === 'success' ? 'success' : 'warning'}>
                  {status.text}
                </Notice>
              )}

              <div className="flex flex-wrap items-center gap-3">
                <Button onClick={() => void calculate()} disabled={saving}>
                  <Calculator className="h-4 w-4" aria-hidden />
                  {saving ? 'Calculating…' : 'Save inputs and calculate estimate'}
                </Button>
                <p className="text-[11px] text-[#64806F]">
                  Inputs are stored for this lot. The breakdown is recomputed each time.
                </p>
              </div>
            </div>
          </SectionCard>
        </div>

        <div className="space-y-5">
          {result ? (
            <>
              <Card>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-sm font-extrabold text-[#0B3D23]">Estimate breakdown</h2>
                  <ProvenanceBadge provenance="ESTIMATE" />
                </div>
                <p className="mt-1 text-[11.5px] leading-relaxed text-[#527663]">
                  {result.channel_label} · {formatKg(result.sellable_quantity_kg)} sellable from{' '}
                  {formatKg(result.quantity_kg)}
                </p>

                <div className="mt-4 space-y-2.5">
                  <div className="flex items-baseline justify-between gap-3">
                    <span className="text-xs text-[#527663]">Gross revenue</span>
                    <span className="text-sm font-extrabold text-[#0B3D23]">
                      {formatMoney(result.gross_revenue)}
                    </span>
                  </div>
                  <div className="flex items-baseline justify-between gap-3">
                    <span className="text-xs text-[#527663]">Packaging</span>
                    <span className="text-sm font-semibold text-[#0B3D23]">
                      −{formatMoney(result.packaging_cost)}
                    </span>
                  </div>
                  <div className="flex items-baseline justify-between gap-3">
                    <span className="text-xs text-[#527663]">Commission</span>
                    <span className="text-sm font-semibold text-[#0B3D23]">
                      −{formatMoney(result.commission_amount)}
                    </span>
                  </div>
                  <div className="flex items-baseline justify-between gap-3">
                    <span className="text-xs text-[#527663]">Other fixed costs</span>
                    <span className="text-sm font-semibold text-[#0B3D23]">
                      −{formatMoney(result.fixed_costs)}
                    </span>
                  </div>
                  <div className="flex items-baseline justify-between gap-3 border-t border-[#EEF5F0] pt-2.5">
                    <span className="text-xs font-bold text-[#204836]">Total expenses</span>
                    <span className="text-sm font-extrabold text-[#0B3D23]">
                      {formatMoney(result.total_expenses)}
                    </span>
                  </div>
                  <div className="flex items-baseline justify-between gap-3">
                    <span className="text-xs font-bold text-[#204836]">Net return</span>
                    <span
                      className={`text-base font-extrabold ${
                        result.net_return < 0 ? 'text-[#B91C1C]' : 'text-[#0F8A4C]'
                      }`}
                    >
                      {netReturnLabel(result.net_return)}
                    </span>
                  </div>
                </div>

                <div className="mt-4 space-y-1 rounded-xl border border-[#E4EFE8] bg-[#F7FAF8] p-3">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-[#5B7C6B]">
                    Price used
                  </p>
                  <p className="text-sm font-extrabold text-[#0B3D23]">
                    {formatPricePerKg(result.retail_price_per_kg)} ·{' '}
                    {usesVerifiedReference(result) ? 'Verified reference' : 'Your own input'}
                  </p>
                  <SourceLine
                    source={result.price_source_label}
                    collectedAt={
                      result.reference_observed_on
                        ? `observed ${result.reference_observed_on}`
                        : undefined
                    }
                  />
                </div>

                <p className="mt-3 text-[10.5px] leading-relaxed text-[#6B8577]">{result.disclaimer}</p>
              </Card>

              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-1">
                <StatCard
                  label="Net return per kg"
                  value={formatMoney(result.net_per_kg)}
                  hint="After packaging, commission and fixed costs"
                  tone={netReturnTone(result.net_return) === 'danger' ? 'danger' : 'positive'}
                  icon={
                    result.net_return < 0 ? (
                      <TrendingDown className="h-4 w-4" aria-hidden />
                    ) : (
                      <TrendingUp className="h-4 w-4" aria-hidden />
                    )
                  }
                />
                <StatCard
                  label="Break-even price"
                  value={formatPricePerKg(result.break_even_price_per_kg)}
                  hint="Retail price at which net return is zero"
                  icon={<CircleDollarSign className="h-4 w-4" aria-hidden />}
                />
                <StatCard
                  label="Sellable quantity"
                  value={formatKg(result.sellable_quantity_kg)}
                  hint={`Wastage ${formatPercent(result.wastage_pct)}`}
                  icon={<Package className="h-4 w-4" aria-hidden />}
                />
              </div>

              <SectionCard
                title="What this calculation assumes"
                subtitle="Read these before acting on the number."
                icon={<Info className="h-5 w-5" aria-hidden />}
              >
                <ul className="space-y-2">
                  {result.assumptions.map((assumption) => (
                    <li
                      key={assumption}
                      className="flex items-start gap-2 text-[11.5px] leading-relaxed text-[#4E7360]"
                    >
                      <ReceiptText className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#4F8B68]" aria-hidden />
                      <span>{assumption}</span>
                    </li>
                  ))}
                </ul>
              </SectionCard>
            </>
          ) : (
            <SectionCard
              title="No estimate yet"
              subtitle="Fill the price and cost inputs, then calculate."
              icon={<Calculator className="h-5 w-5" aria-hidden />}
            >
              <ul className="space-y-2.5 text-[11.5px] leading-relaxed text-[#4E7360]">
                <li>1. Pick a produce lot from your own listings.</li>
                <li>2. Choose a cited retail reference, or type your own observed price.</li>
                <li>3. Enter only the costs you actually expect to pay.</li>
                <li>4. Calculate to see revenue, expenses, net return and break-even.</li>
              </ul>
              <Notice tone="info" className="mt-4">
                This platform does not publish or generate retail prices. An estimate is a planning
                aid, not a quotation.
              </Notice>
            </SectionCard>
          )}
        </div>
      </div>
    </div>
  );
};
