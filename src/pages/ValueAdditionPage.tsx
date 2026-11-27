import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Calculator,
  FlaskConical,
  Info,
  Package,
  Sprout,
} from 'lucide-react';
import {
  getValueAdditionCropIndex,
  calculateProcessing,
} from '../services/api';
import type {
  ValueAdditionCropIndexResponse,
  ValueAdditionProductCard,
  ProcessingCalculationResponse,
} from '../services/api';
import {
  Button,
  EmptyState,
  ErrorState,
  Field,
  Input,
  LoadingState,
  Notice,
  PageHeader,
  SectionCard,
  Select,
  StatCard,
} from '../components/ui';

const CROPS = [
  { id: 'crop_wheat', name: 'Wheat' },
  { id: 'crop_rice', name: 'Rice' },
  { id: 'crop_maize', name: 'Maize' },
  { id: 'crop_ragi', name: 'Ragi (finger millet)' },
  { id: 'crop_tomato', name: 'Tomato' },
  { id: 'crop_potato', name: 'Potato' },
  { id: 'crop_onion', name: 'Onion' },
  { id: 'crop_ginger', name: 'Ginger' },
  { id: 'crop_mango', name: 'Mango' },
  { id: 'crop_banana', name: 'Banana' },
  { id: 'crop_apple', name: 'Apple' },
];

export const ValueAdditionPage: React.FC = () => {
  const navigate = useNavigate();
  const [cropId, setCropId] = useState('crop_tomato');
  const [index, setIndex] = useState<ValueAdditionCropIndexResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // calculator state
  const [rawQty, setRawQty] = useState('100');
  const [ratio, setRatio] = useState('');
  const [rawCost, setRawCost] = useState('0');
  const [processingCost, setProcessingCost] = useState('0');
  const [labourCost, setLabourCost] = useState('0');
  const [electricityCost, setElectricityCost] = useState('0');
  const [packagingCost, setPackagingCost] = useState('0');
  const [transportCost, setTransportCost] = useState('0');
  const [otherCost, setOtherCost] = useState('0');
  const [wastage, setWastage] = useState('0');
  const [sellingPrice, setSellingPrice] = useState('');
  const [calcResult, setCalcResult] = useState<ProcessingCalculationResponse | null>(null);
  const [calcError, setCalcError] = useState<string | null>(null);
  const [calcLoading, setCalcLoading] = useState(false);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    getValueAdditionCropIndex(cropId)
      .then((data) => {
        if (!cancelled) setIndex(data);
      })
      .catch((e) => {
        if (!cancelled) setError(e?.message || 'Failed to load catalogue');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [cropId]);

  const runCalc = async () => {
    setCalcError(null);
    setCalcLoading(true);
    try {
      const result = await calculateProcessing({
        raw_material_quantity_kg: Number(rawQty) || 0,
        conversion_ratio: ratio ? Number(ratio) : null,
        raw_material_cost_total: Number(rawCost) || 0,
        processing_cost_total: Number(processingCost) || 0,
        labour_cost_total: Number(labourCost) || 0,
        electricity_cost_total: Number(electricityCost) || 0,
        packaging_cost_total: Number(packagingCost) || 0,
        transport_cost_total: Number(transportCost) || 0,
        other_cost_total: Number(otherCost) || 0,
        wastage_pct: Number(wastage) || 0,
        selling_price_per_kg: sellingPrice ? Number(sellingPrice) : null,
      });
      setCalcResult(result);
    } catch (e: any) {
      setCalcError(e?.message || 'Calculation failed');
      setCalcResult(null);
    } finally {
      setCalcLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Value addition and processing"
        subtitle="Crop-specific product opportunities and an honest processing calculator. No yield or cost is invented."
      />

      <SectionCard title="Select crop">
        <div className="max-w-sm">
          <Field label="Crop">
            <Select
              value={cropId}
              onChange={(e) => setCropId(e.target.value)}
              options={CROPS.map((c) => ({ value: c.id, label: c.name }))}
            />
          </Field>
        </div>
        {index && (
          <p className="mt-3 text-sm text-[#4F7360]">
            {index.index_name} â€” {index.products.length} products. Status:{' '}
            {index.verification_status}.
          </p>
        )}
      </SectionCard>

      {loading && <LoadingState label="Loading catalogue..." />}
      {error && <ErrorState message={error} />}
      {!loading && !error && index && (
        <>
          <Notice tone="info">
            {index.disclaimer}
          </Notice>
          <div className="grid gap-4 md:grid-cols-2">
            {index.products.map((p: ValueAdditionProductCard) => (
              <SectionCard key={p.product_id} title={p.product_name}>
                <div className="space-y-2 text-sm">
                  <p className="text-[#4F7360]">{p.product_category} Â· {p.processing_method}</p>
                  <p><span className="font-medium">Raw material:</span> {p.required_raw_material} ({p.required_raw_material_grade})</p>
                  <p><span className="font-medium">Stages:</span> {p.processing_stages.join(' â†’ ')}</p>
                  {p.by_products.length > 0 && (
                    <p><span className="font-medium">By-products:</span> {p.by_products.join(', ')}</p>
                  )}
                  <p><span className="font-medium">Packaging:</span> {p.packaging_options.join(', ')}</p>
                  <p><span className="font-medium">Storage:</span> {p.storage_requirements}</p>
                  <div className="mt-2">
                    <p className="font-medium text-xs uppercase text-[#4F7360]">B2B buyer categories</p>
                    <p className="text-sm">{p.b2b_buyer_categories.join(', ') || 'â€”'}</p>
                  </div>
                  <div>
                    <p className="font-medium text-xs uppercase text-[#4F7360]">B2C channels</p>
                    <p className="text-sm">{p.b2c_channels.join(', ') || 'â€”'}</p>
                  </div>
                  <p className="text-xs text-[#92400E] mt-2">
                    Conversion ratio: {p.conversion_ratio_status}. {p.conversion_ratio_note}
                  </p>
                  <p className="text-xs text-[#4F7360]">
                    Verification: {p.verification_status} ({p.provenance_type})
                  </p>
                </div>
              </SectionCard>
            ))}
          </div>

          <SectionCard title="Processing calculator (ESTIMATE)">
            <div className="grid gap-3 md:grid-cols-3">
              <Field label="Raw material quantity (kg)">
                <Input value={rawQty} onChange={(e) => setRawQty(e.target.value)} type="number" />
              </Field>
              <Field label="Conversion ratio (output kg / kg usable raw)">
                <Input value={ratio} onChange={(e) => setRatio(e.target.value)} type="number" step="0.0001" placeholder="e.g. 0.35" />
              </Field>
              <Field label="Wastage %">
                <Input value={wastage} onChange={(e) => setWastage(e.target.value)} type="number" />
              </Field>
              <Field label="Raw material cost (total)">
                <Input value={rawCost} onChange={(e) => setRawCost(e.target.value)} type="number" />
              </Field>
              <Field label="Processing cost (total)">
                <Input value={processingCost} onChange={(e) => setProcessingCost(e.target.value)} type="number" />
              </Field>
              <Field label="Labour cost (total)">
                <Input value={labourCost} onChange={(e) => setLabourCost(e.target.value)} type="number" />
              </Field>
              <Field label="Electricity cost (total)">
                <Input value={electricityCost} onChange={(e) => setElectricityCost(e.target.value)} type="number" />
              </Field>
              <Field label="Packaging cost (total)">
                <Input value={packagingCost} onChange={(e) => setPackagingCost(e.target.value)} type="number" />
              </Field>
              <Field label="Transport cost (total)">
                <Input value={transportCost} onChange={(e) => setTransportCost(e.target.value)} type="number" />
              </Field>
              <Field label="Other cost (total)">
                <Input value={otherCost} onChange={(e) => setOtherCost(e.target.value)} type="number" />
              </Field>
              <Field label="Selling price per kg (finished)">
                <Input value={sellingPrice} onChange={(e) => setSellingPrice(e.target.value)} type="number" />
              </Field>
            </div>
            <div className="mt-4">
              <Button onClick={runCalc} disabled={calcLoading}>
                <Calculator className="mr-2 h-4 w-4" />
                {calcLoading ? 'Calculating...' : 'Calculate'}
              </Button>
            </div>
            {calcError && <ErrorState message={calcError} />}
            {calcResult && (
              <div className="mt-4 space-y-3">
                <div className="grid gap-3 md:grid-cols-4">
                  <StatCard label="Finished quantity (kg)" value={calcResult.finished_quantity_kg ?? 'â€”'} />
                  <StatCard label="Total investment" value={calcResult.total_investment} />
                  <StatCard label="Gross revenue" value={calcResult.gross_revenue ?? 'â€”'} />
                  <StatCard label="Net return" value={calcResult.net_return ?? 'â€”'} />
                </div>
                <div className="grid gap-3 md:grid-cols-3">
                  <StatCard label="Net return per kg" value={calcResult.net_return_per_kg ?? 'â€”'} />
                  <StatCard label="Break-even price per kg" value={calcResult.break_even_price_per_kg ?? 'â€”'} />
                  <StatCard label="Estimated wastage (kg)" value={calcResult.estimated_wastage_quantity_kg} />
                </div>
                <Notice tone="info">
                  {calcResult.assumptions.join(' ')}
                </Notice>
                <p className="text-xs text-[#4F7360]">{calcResult.disclaimer}</p>
              </div>
            )}
          </SectionCard>

          <SectionCard title="Industry connection">
            <p className="text-sm text-[#4F7360]">
              Reuses the Phase B industry discovery module. Open industry connect to see processors
              that handle this crop.
            </p>
            <div className="mt-3">
              <Button variant="secondary" onClick={() => navigate('/industry-connect')}>
                Open industry connect
              </Button>
            </div>
          </SectionCard>
        </>
      )}
      {!loading && !error && !index && (
        <EmptyState title="No catalogue" message="No value-addition catalogue is available for this crop." />
      )}
    </div>
  );
};
