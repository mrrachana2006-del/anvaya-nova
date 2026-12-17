import React, { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  BarChart3,
  CalendarDays,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Factory,
  FlaskConical,
  IndianRupee,
  Leaf,
  Lightbulb,
  ListOrdered,
  Package,
  ShieldCheck,
  Sparkles,
  Wrench,
} from 'lucide-react';
import {
  getAllValueAdditionPathways,
  getMarketPrices,
  getValueAdditionCropIndex,
} from '../services/api';
import type {
  MarketPriceItem,
  ValueAdditionCropIndexResponse,
  ValueAdditionPathwayDetailResponse,
} from '../services/api';
import { useAuth } from '../lib/auth';
import { cx } from '../lib/format';
import {
  modalPriceRangePerKg,
  observationAgeDays,
  observationDateLabel,
  rowsOnLatestDate,
} from '../lib/marketInsights';
import {
  buildRecommendations,
  type FacilityAccess,
  type ProductRecommendation,
  type QualityGrade,
} from '../lib/valueAddition';
import {
  Button,
  EmptyState,
  ErrorState,
  Field,
  Input,
  LoadingState,
  Notice,
  Select,
  PageHeader,
  SectionCard,
  Card,
  StatusBadge,
  ProvenanceBadge,
} from '../components/ui';
import heroTomatoes from '../assets/images/va_hero_tomatoes.jpg';
import heroWheat from '../assets/images/va_hero_wheat.svg';
import heroRice from '../assets/images/va_hero_rice.svg';
import heroMaize from '../assets/images/va_hero_maize.svg';
import heroRagi from '../assets/images/va_hero_ragi.svg';
import heroPotato from '../assets/images/va_hero_potato.svg';
import heroOnion from '../assets/images/va_hero_onion.svg';
import heroGinger from '../assets/images/va_hero_ginger.svg';
import heroMango from '../assets/images/va_hero_mango.svg';
import heroBanana from '../assets/images/va_hero_banana.svg';
import heroApple from '../assets/images/va_hero_apple.svg';
import heroGeneric from '../assets/images/va_hero_generic.svg';
import productSauce from '../assets/images/va_product_sauce.jpg';
import productDried from '../assets/images/va_product_dried.jpg';
import productPowder from '../assets/images/va_product_powder.jpg';
import productPlaceholder from '../assets/images/va_product_placeholder.jpg';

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

const CROP_COMMODITY: Record<string, string> = {
  crop_wheat: 'Wheat',
  crop_rice: 'Rice',
  crop_maize: 'Maize',
  crop_ragi: 'Ragi',
  crop_tomato: 'Tomato',
  crop_potato: 'Potato',
  crop_onion: 'Onion',
  crop_ginger: 'Ginger',
  crop_mango: 'Mango',
  crop_banana: 'Banana',
  crop_apple: 'Apple',
};

const CROP_HERO_IMAGES: Record<string, string> = {
  crop_wheat: heroWheat,
  crop_rice: heroRice,
  crop_maize: heroMaize,
  crop_ragi: heroRagi,
  crop_tomato: heroTomatoes,
  crop_potato: heroPotato,
  crop_onion: heroOnion,
  crop_ginger: heroGinger,
  crop_mango: heroMango,
  crop_banana: heroBanana,
  crop_apple: heroApple,
};

function getHeroImage(cropId: string): string {
  return CROP_HERO_IMAGES[cropId] ?? heroGeneric;
}

const PRODUCT_IMAGE_MAP: Record<string, string> = {
  tomato_puree: productSauce,
  tomato_paste: productSauce,
  tomato_ketchup: productSauce,
  tomato_sauce: productSauce,
  dried_tomato: productDried,
  tomato_powder: productPowder,
  wheat_flour: productPowder,
  semolina_suji: productPowder,
  wheat_bran: productPowder,
  pasta: productSauce,
  bakery_products: productSauce,
  rice_flour: productPowder,
  flattened_rice_poha: productDried,
  puffed_rice_murmura: productDried,
  rice_bran_products: productPowder,
  corn_flour: productPowder,
  maize_starch: productPowder,
  corn_grits: productDried,
  animal_feed: productPlaceholder,
  ragi_flour: productPowder,
  ragi_malt: productPowder,
  ragi_biscuits: productSauce,
  'ready-to-cook_mixes': productPowder,
  potato_chips: productDried,
  potato_flakes: productDried,
  potato_starch: productPowder,
  frozen_potato_products: productPlaceholder,
  onion_powder: productPowder,
  onion_flakes: productDried,
  onion_paste: productSauce,
  dehydrated_onion: productDried,
  ginger_powder: productPowder,
  ginger_paste: productSauce,
  ginger_pickle: productSauce,
  ginger_candy: productSauce,
  dried_ginger: productDried,
  tea_mix: productPowder,
  mango_pulp: productSauce,
  mango_juice: productSauce,
  mango_pickle: productSauce,
  dried_mango: productDried,
  mango_jam: productSauce,
  banana_chips: productDried,
  banana_flour: productPowder,
  banana_puree: productSauce,
  dried_banana: productDried,
  apple_juice: productSauce,
  dried_apple: productDried,
  apple_jam: productSauce,
  apple_puree: productSauce,
  cider_where_legally_applicable: productSauce,
};

function productImage(productId: string): string {
  return PRODUCT_IMAGE_MAP[productId] ?? productPlaceholder;
}

const GRADE_OPTIONS = [
  { value: 'A', label: 'Grade A' },
  { value: 'B', label: 'Grade B' },
  { value: 'C', label: 'Grade C' },
  { value: 'mixed', label: 'Mixed / ungraded' },
];

const FACILITY_OPTIONS = [
  { value: 'available', label: 'Available (nearby/shared)' },
  { value: 'own', label: 'Own processing setup' },
  { value: 'none', label: 'Not arranged yet' },
];

const SCORE_NOTE =
  'Suitability is a transparent rule-based score from grade, facility access, harvest timing and batch size. It is not AI confidence, market demand or a profit forecast.';

function todayIso(): string {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, '0');
  const day = String(now.getDate()).padStart(2, '0');
  return `${now.getFullYear()}-${month}-${day}`;
}

function RecommendationCard({
  recommendation,
  rank,
  expanded,
  onToggle,
  rawPriceText,
  latestObservation,
  rawPriceIsCurrent,
}: {
  recommendation: ProductRecommendation;
  rank: number;
  expanded: boolean;
  onToggle: () => void;
  rawPriceText: string;
  latestObservation: string | null;
  rawPriceIsCurrent: boolean;
}) {
  const { product, pathway, score, factors, description, why, rawMaterials, steps, equipment } = recommendation;
  const isBest = rank === 1;

  return (
    <Card
      className={cx(
        'overflow-hidden transition-shadow',
        isBest ? 'border-indigo-300 ring-2 ring-indigo-200/50' : 'border-slate-200',
        'shadow-card hover:shadow-card-hover'
      )}
    >
      <div className="flex flex-col gap-4 p-4 sm:p-5 lg:flex-row lg:items-center">
        <div className="relative shrink-0">
          <img
            src={productImage(product.product_id)}
            alt={`Illustrative image for ${product.product_name}`}
            title="Illustrative product image"
            className="h-36 w-full rounded-lg object-cover sm:h-40 sm:w-44"
          />
        </div>

        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-xl font-extrabold tracking-tight text-slate-900">{product.product_name}</h3>
          </div>
          <p className="mt-1 text-sm text-slate-500">{description}</p>
        </div>

        <div className="flex shrink-0 flex-row items-center justify-between gap-3 lg:flex-col lg:items-end">
          <div className="flex items-center gap-1.5 rounded-full bg-emerald-600 px-3.5 py-1.5 text-xs font-extrabold text-white shadow-sm">
            <BarChart3 className="h-3.5 w-3.5" />
            <span>Suitability: {score}%</span>
          </div>
          <Button variant="outline" size="sm" onClick={onToggle} className="whitespace-nowrap" aria-expanded={expanded}>
            {expanded ? 'Hide Details' : 'View Details'}
          </Button>
        </div>
      </div>
    </Card>
  );
}

export const ValueAdditionPage: React.FC = () => {
  const navigate = useNavigate();
  const { farmerProfile } = useAuth();
  const farmerState = farmerProfile?.state || 'Karnataka';

  const [cropId, setCropId] = useState('crop_tomato');
  const [index, setIndex] = useState<ValueAdditionCropIndexResponse | null>(null);
  const [pathways, setPathways] = useState<ValueAdditionPathwayDetailResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [grade, setGrade] = useState<QualityGrade>('A');
  const [quantityKg, setQuantityKg] = useState('500');
  const [harvestDate, setHarvestDate] = useState(todayIso());
  const [facility, setFacility] = useState<FacilityAccess>('available');
  const [expandedProduct, setExpandedProduct] = useState<string | null>(null);

  const [marketRows, setMarketRows] = useState<MarketPriceItem[]>([]);
  const [marketLoading, setMarketLoading] = useState(false);
  const autoExpandedRef = useRef(false);

  const commodity = CROP_COMMODITY[cropId] ?? 'Tomato';
  const cropName = index?.crop_name ?? CROPS.find((crop) => crop.id === cropId)?.name ?? 'Crop';

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    setExpandedProduct(null);
    autoExpandedRef.current = false;

    const pathwayRequest =
      cropId === 'crop_tomato'
        ? getAllValueAdditionPathways(cropId).catch(() => [])
        : Promise.resolve([]);

    Promise.all([getValueAdditionCropIndex(cropId), pathwayRequest])
      .then(([cropIndex, cropPathways]) => {
        if (cancelled) return;
        setIndex(cropIndex);
        setPathways(cropPathways);
      })
      .catch((requestError: unknown) => {
        if (cancelled) return;
        setIndex(null);
        setPathways([]);
        setError(requestError instanceof Error ? requestError.message : 'Failed to load catalogue');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [cropId]);

  useEffect(() => {
    let cancelled = false;
    setMarketLoading(true);
    getMarketPrices(commodity, { state: farmerState }, 1000)
      .then((response) => {
        if (!cancelled) setMarketRows(response.data);
      })
      .catch(() => {
        if (!cancelled) setMarketRows([]);
      })
      .finally(() => {
        if (!cancelled) setMarketLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [commodity, farmerState]);

  const recommendations = useMemo(() => {
    if (!index) return [];
    return buildRecommendations(index.products, pathways, {
      cropName,
      grade,
      quantityKg: Math.max(0, Number(quantityKg) || 0),
      harvestDate,
      facility,
    });
  }, [index, pathways, cropName, grade, quantityKg, harvestDate, facility]);

  useEffect(() => {
    if (autoExpandedRef.current || recommendations.length === 0) return;
    autoExpandedRef.current = true;
    setExpandedProduct(recommendations[0].product.product_id);
  }, [recommendations]);

  const latestRows = rowsOnLatestDate(marketRows);
  const priceRange = modalPriceRangePerKg(latestRows);
  const latestDate = latestRows[0]?.arrival_date ?? null;
  const ageDays = observationAgeDays(latestDate);
  const rawPriceIsCurrent = ageDays !== null && ageDays <= 1;

  const rawPriceText = marketLoading
    ? 'Loading the latest official mandi observation...'
    : priceRange
    ? `₹${priceRange.minPerKg.toFixed(2)}–₹${priceRange.maxPerKg.toFixed(2)}/kg modal across ${priceRange.districtCount} district${priceRange.districtCount === 1 ? '' : 's'} and ${priceRange.marketCount} mandi${priceRange.marketCount === 1 ? '' : 's'} in ${farmerState}, observed ${observationDateLabel(latestDate)} (Agmarknet). Your farmgate price may differ.`
    : `No verified ${commodity} price is available for ${farmerState} in the ingested Agmarknet records. The page shows "price unavailable" rather than inventing one.`;

  const openRecommendations = () => {
    setExpandedProduct(recommendations[0]?.product.product_id ?? null);
    document.getElementById('value-addition-recommendations')?.scrollIntoView({
      behavior: 'smooth',
      block: 'start',
    });
  };

  return (
    <div className="space-y-6">
      <SectionCard title="Value Addition" flushBody className="overflow-hidden">
        <div className="grid min-h-[170px] md:grid-cols-[260px_1fr] lg:grid-cols-[320px_1fr]">
          <img
            src={getHeroImage(cropId)}
            alt={`${cropName} crop`}
            className="h-full min-h-[150px] w-full object-cover"
          />
          <div className="relative flex flex-col justify-center gap-2 bg-gradient-to-r from-indigo-50 via-indigo-100/50 to-indigo-100 px-6 py-6 md:px-9">
            <ProvenanceBadge provenance="ESTIMATE" size="xs" className="w-fit" />
            <h1 className="max-w-2xl text-2xl font-extrabold leading-tight tracking-tight text-slate-900 md:text-3xl">
              Value-Added Product Recommendations
            </h1>
            <p className="max-w-2xl text-sm leading-relaxed text-slate-600">
              Choose your crop, grade, quantity and facility access to see which processing routes
              fit. No conversion ratio, yield, cost or finished-product price is invented.
            </p>
            <div className="mt-1 flex flex-wrap gap-3 text-[11px] font-semibold text-emerald-700">
              <span className="flex items-center gap-1">
                <Leaf className="h-3.5 w-3.5" /> Crop-specific
              </span>
              <span className="flex items-center gap-1">
                <ShieldCheck className="h-3.5 w-3.5" /> FSSAI where verified
              </span>
              <span className="flex items-center gap-1">
                <IndianRupee className="h-3.5 w-3.5" /> Raw mandi price included
              </span>
            </div>
          </div>
        </div>
      </SectionCard>

      <SectionCard title="Your Crop Details" subtitle="These four inputs drive the transparent match score">
        <div className="flex flex-wrap items-center gap-2 mb-4">
          <span className="flex h-7 w-7 items-center justify-center rounded-full bg-indigo-100 text-indigo-700">
            <Leaf className="h-4 w-4" />
          </span>
          <div>
            <h2 className="text-base font-extrabold text-slate-900">Your Crop Details</h2>
            <p className="text-[11px] text-slate-500">These four inputs drive the transparent match score.</p>
          </div>
          <span className="ml-auto hidden rounded-full bg-slate-100 px-2.5 py-1 text-[10.5px] font-semibold text-slate-500 sm:block">
            {farmerState}
          </span>
        </div>

        <div className="mt-4 grid gap-3 md:grid-cols-2 xl:grid-cols-[1.15fr_1fr_1fr_1fr_1.25fr_auto] xl:items-end">
          <Field label="Crop">
            <Select
              value={cropId}
              onChange={(event) => setCropId(event.target.value)}
              options={CROPS.map((crop) => ({ value: crop.id, label: crop.name }))}
            />
          </Field>

          <Field label="Quality Grade">
            <Select
              value={grade}
              onChange={(event) => setGrade(event.target.value as QualityGrade)}
              options={GRADE_OPTIONS}
            />
          </Field>

          <Field label="Quantity Available">
            <div className="relative">
              <Input
                type="number"
                min="0"
                step="1"
                value={quantityKg}
                onChange={(event) => setQuantityKg(event.target.value)}
                className="pr-10"
              />
              <span className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-xs font-semibold text-slate-400">kg</span>
            </div>
          </Field>

          <Field label="Harvest Date">
            <div className="relative">
              <CalendarDays className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <Input
                type="date"
                value={harvestDate}
                max={todayIso()}
                onChange={(event) => setHarvestDate(event.target.value)}
                className="pl-9"
              />
            </div>
          </Field>

          <Field label="Processing Facility">
            <div className="relative">
              <Factory className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <Select
                value={facility}
                onChange={(event) => setFacility(event.target.value as FacilityAccess)}
                options={FACILITY_OPTIONS}
                className="pl-9"
              />
            </div>
          </Field>

          <Button onClick={openRecommendations} className="h-[42px] whitespace-nowrap">
            <Sparkles className="mr-2 h-4 w-4" />
            Get Recommendations
          </Button>
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-x-2 gap-y-1 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-[11px] text-slate-500">
          <IndianRupee className="h-3.5 w-3.5 shrink-0 text-indigo-600" />
          <span className="font-semibold text-emerald-700">Raw-material reference:</span>
          <span>{rawPriceText}</span>
          {!marketLoading && priceRange === null && (
            <StatusBadge tone="warning" size="xs">Price unavailable</StatusBadge>
          )}
        </div>
      </SectionCard>

      <SectionCard
        id="value-addition-recommendations"
        title="Top Recommendations"
        subtitle={SCORE_NOTE}
        icon={<Lightbulb className="h-5 w-5" />}
        actions={
          <StatusBadge tone="info" size="xs">
            {recommendations.length} route{recommendations.length === 1 ? '' : 's'} for {cropName}
          </StatusBadge>
        }
      >
        {loading && <LoadingState label="Loading crop catalogue..." />}
        {error && <ErrorState message={error} />}
        {!loading && !error && !index && (
          <EmptyState title="No catalogue" message="No value-addition catalogue is available for this crop." />
        )}
        {!loading && !error && index && recommendations.length === 0 && (
          <EmptyState title="No products listed" message="This crop catalogue has no product cards yet." />
        )}

        {!loading && !error && recommendations.map((recommendation, idx) => (
          <RecommendationCard
            key={recommendation.product.product_id}
            recommendation={recommendation}
            rank={idx + 1}
            expanded={expandedProduct === recommendation.product.product_id}
            onToggle={() =>
              setExpandedProduct((current) =>
                current === recommendation.product.product_id ? null : recommendation.product.product_id
              )
            }
            rawPriceText={rawPriceText}
            latestObservation={latestDate}
            rawPriceIsCurrent={rawPriceIsCurrent}
          />
        ))}

        {!loading && !error && index && (
          <Notice tone="info" className="mt-4">
            {index.disclaimer} {index.labour_energy_note}
          </Notice>
        )}

        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-white p-4 shadow-card">
          <div className="flex items-center gap-2 text-xs text-slate-500">
            <Factory className="h-4 w-4 text-indigo-600" />
            <span>
              Need a buyer or a processing partner? The industry directory lists registered
              processors; verification status is shown on each profile.
            </span>
          </div>
          <Button variant="secondary" onClick={() => navigate('/industry-connect')}>
            Open industry connect
          </Button>
        </div>
      </SectionCard>
    </div>
  );
};