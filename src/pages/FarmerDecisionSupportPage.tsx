import React, { useState } from 'react';
import {
  Lightbulb,
  TrendingUp,
  Info,
  Calculator,
} from 'lucide-react';
import { PageId } from '../data/types';
import { evaluateIntegratedDecision } from '../services/api';
import type { DecisionIntegratedResponse } from '../services/api';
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
  ProvenanceBadge,
  StatusBadge,
} from '../components/ui';

interface Props {
  onNavigate: (page: PageId) => void;
}

export const FarmerDecisionSupportPage: React.FC<Props> = ({ onNavigate }) => {
  const [crop, setCrop] = useState('Tomato');
  const [qty, setQty] = useState('100');
  const [grade, setGrade] = useState('A');
  const [mandiPrice, setMandiPrice] = useState('28');
  const [storageDays, setStorageDays] = useState('7');
  const [storageCostPerDay, setStorageCostPerDay] = useState('50');
  const [transport, setTransport] = useState('100');
  const [handling, setHandling] = useState('50');
  const [buyerOffer, setBuyerOffer] = useState('30');
  const [b2cPrice, setB2cPrice] = useState('40');
  const [b2cWastage, setB2cWastage] = useState('10');
  const [convRatio, setConvRatio] = useState('0.35');
  const [vaSellingPrice, setVaSellingPrice] = useState('80');
  const [futurePrice, setFuturePrice] = useState('35');
  const [result, setResult] = useState<DecisionIntegratedResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = async () => {
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const res = await evaluateIntegratedDecision({
        crop,
        quantity_kg: Number(qty) || 0,
        grade,
        current_market_price: mandiPrice ? Number(mandiPrice) : null,
        market_price_source: 'user-entered',
        storage_duration_days: Number(storageDays) || 0,
        storage_cost_per_day: Number(storageCostPerDay) || 0,
        transport_cost: Number(transport) || 0,
        handling_cost: Number(handling) || 0,
        processing_cost_per_kg: 5,
        processing_conversion_ratio: convRatio ? Number(convRatio) : null,
        processing_selling_price_per_kg: vaSellingPrice ? Number(vaSellingPrice) : null,
        buyer_offer_price: buyerOffer ? Number(buyerOffer) : null,
        b2c_price_per_kg: b2cPrice ? Number(b2cPrice) : null,
        b2c_wastage_pct: Number(b2cWastage) || 0,
        b2c_packaging_cost_per_kg: 4,
        b2c_transport_cost_total: 100,
        b2c_commission_pct: 5,
        expected_future_price_per_kg: futurePrice ? Number(futurePrice) : null,
      });
      setResult(res);
    } catch (e: any) {
      setError(e?.message || 'Evaluation failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="What to do with my produce?"
        subtitle="Compare selling, storing and processing options using your own inputs. Results are estimates, not guarantees."
        eyebrow="Decision Support"
        icon={<Lightbulb className="h-6 w-6" />}
        actions={
          <ProvenanceBadge provenance="ESTIMATE" size="xs" />
        }
      />

      <SectionCard title="Inputs" subtitle="Enter your crop, quantity, grade and cost assumptions">
        <div className="grid gap-3 md:grid-cols-4">
          <Field label="Crop">
            <Select
              value={crop}
              onChange={(e) => setCrop(e.target.value)}
              options={[
                { value: 'Tomato', label: 'Tomato' },
                { value: 'Onion', label: 'Onion' },
                { value: 'Potato', label: 'Potato' },
              ]}
            />
          </Field>
          <Field label="Quantity (kg)">
            <Input value={qty} onChange={(e) => setQty(e.target.value)} type="number" />
          </Field>
          <Field label="Grade">
            <Select
              value={grade}
              onChange={(e) => setGrade(e.target.value)}
              options={[
                { value: 'A', label: 'A' },
                { value: 'B', label: 'B' },
                { value: 'C', label: 'C' },
              ]}
            />
          </Field>
          <Field label="Mandi price/kg">
            <Input value={mandiPrice} onChange={(e) => setMandiPrice(e.target.value)} type="number" />
          </Field>
          <Field label="Storage days">
            <Input value={storageDays} onChange={(e) => setStorageDays(e.target.value)} type="number" />
          </Field>
          <Field label="Storage cost/day">
            <Input value={storageCostPerDay} onChange={(e) => setStorageCostPerDay(e.target.value)} type="number" />
          </Field>
          <Field label="Transport cost">
            <Input value={transport} onChange={(e) => setTransport(e.target.value)} type="number" />
          </Field>
          <Field label="Handling cost">
            <Input value={handling} onChange={(e) => setHandling(e.target.value)} type="number" />
          </Field>
          <Field label="Buyer offer/kg">
            <Input value={buyerOffer} onChange={(e) => setBuyerOffer(e.target.value)} type="number" />
          </Field>
          <Field label="B2C price/kg">
            <Input value={b2cPrice} onChange={(e) => setB2cPrice(e.target.value)} type="number" />
          </Field>
          <Field label="B2C wastage %">
            <Input value={b2cWastage} onChange={(e) => setB2cWastage(e.target.value)} type="number" />
          </Field>
          <Field label="Conversion ratio">
            <Input value={convRatio} onChange={(e) => setConvRatio(e.target.value)} type="number" step="0.0001" />
          </Field>
          <Field label="VA selling price/kg">
            <Input value={vaSellingPrice} onChange={(e) => setVaSellingPrice(e.target.value)} type="number" />
          </Field>
          <Field label="Expected future price/kg">
            <Input value={futurePrice} onChange={(e) => setFuturePrice(e.target.value)} type="number" />
          </Field>
        </div>
        <div className="mt-4">
          <Button onClick={run} disabled={loading} icon={<Calculator className="mr-2 h-4 w-4" />}>
            {loading ? 'Evaluating...' : 'Evaluate'}
          </Button>
        </div>
      </SectionCard>

      {loading && <LoadingState label="Evaluating options..." />}
      {error && <ErrorState message={error} onRetry={run} />}
      {result && (
        <>
          <Notice tone="info">{result.disclaimer}</Notice>
          <SectionCard title="Comparison" subtitle="All monetary values in ₹ per kg unless noted">
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50 text-left text-slate-500 font-extrabold uppercase tracking-wider text-[10.5px]">
                    <th className="py-2">Option</th>
                    <th className="py-2">Status</th>
                    <th className="py-2 text-right">Gross</th>
                    <th className="py-2 text-right">Expenses</th>
                    <th className="py-2 text-right">Net return</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {result.options.map((o) => (
                    <tr key={o.option} className="hover:bg-slate-50/50">
                      <td className="py-2 font-medium">{o.label}</td>
                      <td className="py-2">
                        <StatusBadge
                          tone={
                            o.data_status === 'LIVE' ? 'success' :
                            o.data_status === 'ESTIMATE' ? 'warning' :
                            o.data_status === 'DEMONSTRATION' ? 'info' : 'neutral'
                          }
                          size="xs"
                        >
                          {o.data_status}
                        </StatusBadge>
                      </td>
                      <td className="py-2 text-right font-mono tabular-nums">{o.gross_revenue ?? '—'}</td>
                      <td className="py-2 text-right font-mono tabular-nums">{o.total_expenses ?? '—'}</td>
                      <td className="py-2 text-right font-extrabold tabular-nums">
                        {o.net_return ?? '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </SectionCard>
          <SectionCard title="Recommendation" icon={<TrendingUp className="h-5 w-5" />}>
            <div className="space-y-3">
              <p className="font-semibold text-slate-900">{result.recommendation}</p>
              <p className="text-sm text-slate-500">{result.recommendation_reason}</p>
              {result.missing_data.length > 0 && (
                <div>
                  <p className="text-xs font-medium text-amber-700">Missing data:</p>
                  <ul className="list-disc pl-5 text-xs text-amber-600">
                    {result.missing_data.map((m, i) => <li key={i}>{m}</li>)}
                  </ul>
                </div>
              )}
              <p className="text-xs text-slate-500">{result.assumptions.join(' ')}</p>
            </div>
          </SectionCard>
        </>
      )}
      {!result && !loading && !error && (
        <EmptyState title="No evaluation yet" message="Enter inputs and click Evaluate." icon={<Lightbulb className="h-8 w-8 text-slate-300" />} />
      )}
    </div>
  );
};