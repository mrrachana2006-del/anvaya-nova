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
import { Button, EmptyState, ErrorState, Field, Input, LoadingState, Notice, Select } from '../components/ui';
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

// Map crop IDs to hero images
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

// Map product IDs to appropriate product images
const PRODUCT_IMAGE_MAP: Record<string, string> = {
  // Tomato products
  tomato_puree: productSauce,
  tomato_paste: productSauce,
  tomato_ketchup: productSauce,
  tomato_sauce: productSauce,
  dried_tomato: productDried,
  tomato_powder: productPowder,
  // Wheat products
  wheat_flour: productPowder,
  semolina_suji: productPowder,
  wheat_bran: productPowder,
  pasta: productSauce,
  bakery_products: productSauce,
  // Rice products
  rice_flour: productPowder,
  flattened_rice_poha: productDried,
  puffed_rice_murmura: productDried,
  rice_bran_products: productPowder,
  // Maize products
  corn_flour: productPowder,
  maize_starch: productPowder,
  corn_grits: productDried,
  animal_feed: productPlaceholder,
  // Ragi products
  ragi_flour: productPowder,
  ragi_malt: productPowder,
  ragi_biscuits: productSauce,
  'ready-to-cook_mixes': productPowder,
  // Potato products
  potato_chips: productDried,
  potato_flakes: productDried,
  potato_starch: productPowder,
  frozen_potato_products: productPlaceholder,
  // Onion products
  onion_powder: productPowder,
  onion_flakes: productDried,
  onion_paste: productSauce,
  dehydrated_onion: productDried,
  // Ginger products
  ginger_powder: productPowder,
  ginger_paste: productSauce,
  ginger_pickle: productSauce,
  ginger_candy: productSauce,
  dried_ginger: productDried,
  tea_mix: productPowder,
  // Mango products
  mango_pulp: productSauce,
  mango_juice: productSauce,
  mango_pickle: productSauce,
  dried_mango: productDried,
  mango_jam: productSauce,
  // Banana products
  banana_chips: productDried,
  banana_flour: productPowder,
  banana_puree: productSauce,
  dried_banana: productDried,
  // Apple products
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

function DetailBlock({
  icon: Icon,
  title,
  children,
  className,
}: {
  icon: React.ComponentType<{ className?: string }>;
  title: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={cx('min-w-0', className)}>
      <div className="flex items-center gap-1.5 text-[11px] font-extrabold uppercase tracking-wide text-[#0D3B23]">
        <Icon className="h-3.5 w-3.5 shrink-0 text-[#17834A]" />
        <span>{title}</span>
      </div>
      <div className="mt-1.5 text-xs leading-relaxed text-[#4F7360]">{children}</div>
    </div>
  );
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
  const { product, pathway, score, factors, description, why, rawMaterials, steps, equipment } =
    recommendation;
  const isBest = rank === 1;

  return (
    <article
      className={cx(
        'overflow-hidden rounded-2xl border bg-white shadow-soft transition-shadow',
        isBest ? 'border-[#2E8B57] ring-2 ring-[#2E8B57]/15' : 'border-[#DFEBE3]',
      )}
    >
      <div className="flex flex-col gap-4 p-4 sm:p-5 lg:flex-row lg:items-center">
        <div className="relative shrink-0">
          <img
            src={productImage(product.product_id)}
            alt={`Illustrative image for ${product.product_name}`}
            title="Illustrative product image"
            className="h-36 w-full rounded-xl object-cover sm:h-40 sm:w-44"
          />
          {isBest && (
            <span className="absolute -left-2 -top-2 rounded-lg bg-[#168044] px-2.5 py-1 text-[11px] font-extrabold text-white shadow-md">
              #1 Best Match
            </span>
          )}
        </div>

        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-xl font-black tracking-tight text-[#0B3A22]">
              {product.product_name}
            </h3>
            {pathway && (
              <span className="rounded-full bg-[#E7F6ED] px-2 py-0.5 text-[10px] font-bold text-[#0F6B38]">
                FSSAI pathway
              </span>
            )}
            {!pathway && (
              <span className="rounded-full bg-[#FEF3C7] px-2 py-0.5 text-[10px] font-bold text-[#92400E]">
                Qualitative · pending verification
              </span>
            )}
          </div>
          <p className="mt-1 text-sm text-[#4F7360]">{description}</p>
          <div className="mt-2.5 flex flex-wrap gap-1.5">
            {factors
              .filter((factor) => factor.delta > 0)
              .slice(0, 4)
              .map((factor) => (
                <span
                  key={factor.key}
                  className="rounded-full border border-[#D8EADF] bg-[#F4FBF6] px-2 py-0.5 text-[10.5px] font-semibold text-[#315F48]"
                >
                  {factor.label}
                </span>
              ))}
          </div>
        </div>

        <div className="flex shrink-0 flex-row items-center justify-between gap-3 lg:flex-col lg:items-end">
          <div
            className="flex items-center gap-1.5 rounded-full bg-[#1F7A45] px-3.5 py-1.5 text-xs font-extrabold text-white shadow-sm"
            title={SCORE_NOTE}
          >
            <BarChart3 className="h-3.5 w-3.5" />
            <span>Suitability: {score}%</span>
          </div>
          <button
            type="button"
            onClick={onToggle}
            className="flex items-center gap-1.5 rounded-xl border border-[#CFE0D5] bg-white px-3.5 py-2 text-xs font-bold text-[#123D29] transition-colors hover:bg-[#F3FAF5]"
            aria-expanded={expanded}
          >
            {expanded ? 'Hide Details' : 'View Details'}
            {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          </button>
        </div>
      </div>

      {expanded && (
        <div className="border-t border-[#E5F0E9] bg-[#FCFEFD] p-4 sm:p-5">
          <div className="grid gap-x-5 gap-y-4 sm:grid-cols-2 xl:grid-cols-3">
            <DetailBlock icon={CheckCircle2} title="Why This?">
              <p>{why}</p>
              <p className="mt-1 text-[10.5px] text-[#6C8C7B]">
                Rule-based fit, not a demand or profit forecast.
              </p>
            </DetailBlock>

            <DetailBlock icon={Leaf} title="Required Raw Materials">
              <p>{rawMaterials}</p>
            </DetailBlock>

            <DetailBlock icon={ListOrdered} title="Processing Steps">
              <ol className="space-y-0.5">
                {steps.slice(0, 6).map((step, index) => (
                  <li key={`${step}-${index}`}>
                    <span className="font-bold text-[#0D472B]">{index + 1}.</span> {step}
                  </li>
                ))}
              </ol>
            </DetailBlock>

            <DetailBlock icon={Wrench} title="Equipment Needed">
              <p>{equipment.join(', ')}</p>
              <p className="mt-1 text-[10.5px] text-[#6C8C7B]">
                Equipment categories are named in the verified process description. Capacities and
                prices are not provided; obtain local quotes.
              </p>
            </DetailBlock>

            <DetailBlock icon={Package} title="Storage & Packaging">
              <p>{recommendation.storagePackaging}</p>
            </DetailBlock>

            <DetailBlock icon={ShieldCheck} title="Safety Considerations">
              <p>{recommendation.safety}</p>
            </DetailBlock>
          </div>

          <div className="mt-4 grid gap-3 lg:grid-cols-2">
            <div className="rounded-xl border border-[#DCEBE2] bg-white p-3">
              <div className="flex items-center gap-1.5 text-[11px] font-extrabold uppercase tracking-wide text-[#0D3B23]">
                <IndianRupee className="h-3.5 w-3.5 text-[#17834A]" />
                Raw-material price reference
              </div>
              <p className="mt-1 text-xs leading-relaxed text-[#4F7360]">{rawPriceText}</p>
              <div className="mt-2 flex flex-wrap items-center gap-2 text-[10.5px]">
                <span
                  className={cx(
                    'rounded-full px-2 py-0.5 font-bold',
                    rawPriceIsCurrent
                      ? 'bg-[#DCFCE7] text-[#166534]'
                      : 'bg-[#FEF3C7] text-[#92400E]',
                  )}
                >
                  {latestObservation
                    ? rawPriceIsCurrent
                      ? `Current · ${observationDateLabel(latestObservation)}`
                      : `Latest available · ${observationDateLabel(latestObservation)}`
                    : 'No current observation'}
                </span>
                <span className="rounded-full bg-[#F3F4F6] px-2 py-0.5 font-bold text-[#4B5563]">
                  Finished-product price unavailable
                </span>
              </div>
              <p className="mt-1.5 text-[10.5px] leading-relaxed text-[#6C8C7B]">
                Finished-product prices are not shown because no verified processed-product price
                source is configured. Do not read a profit from this page.
              </p>
            </div>

            <div className="rounded-xl border border-[#DCEBE2] bg-white p-3">
              <div className="flex items-center gap-1.5 text-[11px] font-extrabold uppercase tracking-wide text-[#0D3B23]">
                <FlaskConical className="h-3.5 w-3.5 text-[#17834A]" />
                Input-output basis
              </div>
              <p className="mt-1 text-xs leading-relaxed text-[#4F7360]">
                {recommendation.inputOutputNote}
              </p>
              <p className="mt-1.5 text-[10.5px] leading-relaxed text-[#6C8C7B]">
                No expected output is calculated here. Enter your own batch assumptions in a
                processing plan and treat every result as an estimate.
              </p>
            </div>
          </div>

          <div className="mt-3 grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
            {factors.map((factor) => (
              <div
                key={factor.key}
                className="rounded-xl border border-[#E3EEE7] bg-white px-3 py-2"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[10.5px] font-bold text-[#315F48]">{factor.label}</span>
                  <span
                    className={cx(
                      'text-[11px] font-black',
                      factor.delta > 0
                        ? 'text-[#15803D]'
                        : factor.delta < 0
                          ? 'text-[#B45309]'
                          : 'text-[#6B7280]',
                    )}
                  >
                    {factor.delta > 0 ? '+' : ''}
                    {factor.delta}
                  </span>
                </div>
                <p className="mt-0.5 text-[10px] leading-snug text-[#6C8C7B]">{factor.detail}</p>
              </div>
            ))}
          </div>

          {pathway ? (
            <details className="mt-3 rounded-xl border border-[#DCEBE2] bg-white p-3">
              <summary className="cursor-pointer text-xs font-extrabold text-[#0D3B23]">
                Verified FSSAI / CFTRI process basis
              </summary>
              <div className="mt-3 grid gap-4 text-xs leading-relaxed text-[#4F7360] md:grid-cols-2">
                <div>
                  <h4 className="font-bold text-[#0D3B23]">Regulatory reference</h4>
                  <p>{pathway.regulatory_standard_reference}</p>
                  <h4 className="mt-3 font-bold text-[#0D3B23]">Mandatory limits</h4>
                  <p>
                    Minimum Brix: {pathway.mandatory_fssai_standards.minimum_tss_brix}°Bx
                    {pathway.mandatory_fssai_standards.minimum_acidity_percent != null
                      ? ` · Minimum acidity: ${pathway.mandatory_fssai_standards.minimum_acidity_percent}%`
                      : ''}
                    {pathway.mandatory_fssai_standards.maximum_moisture_percent != null
                      ? ` · Maximum moisture: ${pathway.mandatory_fssai_standards.maximum_moisture_percent}%`
                      : ''}
                  </p>
                  <p className="mt-1">{pathway.mandatory_fssai_standards.pathogen_limits}</p>
                </div>
                <div>
                  <h4 className="font-bold text-[#0D3B23]">Process parameters</h4>
                  <p>
                    <span className="font-semibold">Break:</span>{' '}
                    {pathway.technical_processing_parameters.break_method}
                  </p>
                  <p className="mt-1">
                    <span className="font-semibold">Thermal:</span>{' '}
                    {pathway.technical_processing_parameters.thermal_treatment}
                  </p>
                  <p className="mt-1">
                    <span className="font-semibold">Concentration:</span>{' '}
                    {pathway.technical_processing_parameters.concentration_technology}
                  </p>
                  <p className="mt-1">
                    <span className="font-semibold">Input-output basis:</span>{' '}
                    {pathway.technical_processing_parameters.theoretical_input_output_basis}
                  </p>
                </div>
                <div>
                  <h4 className="font-bold text-[#0D3B23]">Raw-material suitability</h4>
                  <p>Maturity: {pathway.raw_material_suitability_criteria.recommended_maturity_stage}</p>
                  <p>Colour: {pathway.raw_material_suitability_criteria.color_requirement}</p>
                  <p>Tolerated: {pathway.raw_material_suitability_criteria.tolerated_defects}</p>
                  <p>
                    Prohibited: {pathway.raw_material_suitability_criteria.prohibited_defects.join('; ')}
                  </p>
                </div>
                <div>
                  <h4 className="font-bold text-[#0D3B23]">Source & limitation</h4>
                  <p>{pathway.source_name}</p>
                  <p className="mt-1">{pathway.operational_limitations_and_disclaimer}</p>
                  {pathway.source_url && (
                    <a
                      href={pathway.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="mt-1 inline-block font-semibold text-[#0F6B38] underline"
                    >
                      Open official source
                    </a>
                  )}
                </div>
              </div>
            </details>
          ) : (
            <p className="mt-3 rounded-xl border border-[#FDE68A] bg-[#FFFBEB] p-3 text-xs leading-relaxed text-[#92400E]">
              This crop does not yet have a verified FSSAI pathway file. Product and process details
              are qualitative catalogue information and remain pending verification.
            </p>
          )}
        </div>
      )}
    </article>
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
      : `No verified ${commodity} price is available for ${farmerState} in the ingested Agmarknet records. The page shows “price unavailable” rather than inventing one.`;

  const openRecommendations = () => {
    setExpandedProduct(recommendations[0]?.product.product_id ?? null);
    document.getElementById('value-addition-recommendations')?.scrollIntoView({
      behavior: 'smooth',
      block: 'start',
    });
  };

  return (
    <div className="space-y-6">
      <section className="overflow-hidden rounded-2xl border border-[#D8E7DE] bg-white shadow-soft">
        <div className="grid min-h-[170px] md:grid-cols-[260px_1fr] lg:grid-cols-[320px_1fr]">
          <img
            src={getHeroImage(cropId)}
            alt={`${cropName} crop`}
            className="h-full min-h-[150px] w-full object-cover"
          />
          <div className="relative flex flex-col justify-center gap-2 bg-gradient-to-r from-[#F2FBEC] via-[#EDF9E6] to-[#DFF3D5] px-6 py-6 md:px-9">
            <span className="w-fit rounded-full border border-[#BFE3C8] bg-white/75 px-2.5 py-1 text-[10.5px] font-extrabold uppercase tracking-wide text-[#166534]">
              Rule-based guidance
            </span>
            <h1 className="max-w-2xl text-2xl font-black leading-tight tracking-tight text-[#0B3A22] md:text-3xl">
              Value-Added Product Recommendations
            </h1>
            <p className="max-w-2xl text-sm leading-relaxed text-[#3F6651]">
              Choose your crop, grade, quantity and facility access to see which processing routes
              fit. No conversion ratio, yield, cost or finished-product price is invented.
            </p>
            <div className="mt-1 flex flex-wrap gap-3 text-[11px] font-semibold text-[#315F48]">
              <span className="flex items-center gap-1">
                <Leaf className="h-3.5 w-3.5 text-[#17834A]" /> Crop-specific
              </span>
              <span className="flex items-center gap-1">
                <ShieldCheck className="h-3.5 w-3.5 text-[#17834A]" /> FSSAI where verified
              </span>
              <span className="flex items-center gap-1">
                <IndianRupee className="h-3.5 w-3.5 text-[#17834A]" /> Raw mandi price included
              </span>
            </div>
          </div>
        </div>
      </section>

      <section className="rounded-2xl border border-[#DFEBE3] bg-white p-5 shadow-soft">
        <div className="flex flex-wrap items-center gap-2">
          <span className="flex h-7 w-7 items-center justify-center rounded-full bg-[#E7F6ED] text-[#147942]">
            <Leaf className="h-4 w-4" />
          </span>
          <div>
            <h2 className="text-base font-extrabold text-[#0C3B24]">Your Crop Details</h2>
            <p className="text-[11px] text-[#587B68]">
              These four inputs drive the transparent match score.
            </p>
          </div>
          <span className="ml-auto hidden rounded-full bg-[#F4F9F6] px-2.5 py-1 text-[10.5px] font-semibold text-[#537764] sm:block">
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
              <span className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-xs font-semibold text-[#6E907E]">
                kg
              </span>
            </div>
          </Field>

          <Field label="Harvest Date">
            <div className="relative">
              <CalendarDays className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#6E907E]" />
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
              <Factory className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#6E907E]" />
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

        <div className="mt-4 flex flex-wrap items-center gap-x-2 gap-y-1 rounded-xl border border-[#E0EEE5] bg-[#F7FBF8] px-3 py-2 text-[11px] text-[#4F7360]">
          <IndianRupee className="h-3.5 w-3.5 shrink-0 text-[#17834A]" />
          <span className="font-semibold text-[#315F48]">Raw-material reference:</span>
          <span>{rawPriceText}</span>
          {!marketLoading && priceRange === null && (
            <span className="rounded-full bg-[#FEF3C7] px-2 py-0.5 font-bold text-[#92400E]">
              Price unavailable
            </span>
          )}
        </div>
      </section>

      <section id="value-addition-recommendations" className="scroll-mt-6 space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 className="flex items-center gap-2 text-lg font-black text-[#0B3A22]">
              <span className="flex h-7 w-7 items-center justify-center rounded-full bg-[#FFF7D6] text-[#B45309]">
                <Lightbulb className="h-4 w-4" />
              </span>
              Top Recommendations
            </h2>
            <p className="mt-1 max-w-3xl text-xs leading-relaxed text-[#587B68]">
              {SCORE_NOTE}
            </p>
          </div>
          <span className="rounded-full bg-[#E7F6ED] px-3 py-1 text-[11px] font-bold text-[#0F6B38]">
            {recommendations.length} route{recommendations.length === 1 ? '' : 's'} for {cropName}
          </span>
        </div>

        {loading && <LoadingState label="Loading crop catalogue..." />}
        {error && <ErrorState message={error} />}
        {!loading && !error && !index && (
          <EmptyState
            title="No catalogue"
            message="No value-addition catalogue is available for this crop."
          />
        )}
        {!loading && !error && index && recommendations.length === 0 && (
          <EmptyState
            title="No products listed"
            message="This crop catalogue has no product cards yet."
          />
        )}

        {!loading &&
          !error &&
          recommendations.map((recommendation, index) => (
            <RecommendationCard
              key={recommendation.product.product_id}
              recommendation={recommendation}
              rank={index + 1}
              expanded={expandedProduct === recommendation.product.product_id}
              onToggle={() =>
                setExpandedProduct((current) =>
                  current === recommendation.product.product_id
                    ? null
                    : recommendation.product.product_id,
                )
              }
              rawPriceText={rawPriceText}
              latestObservation={latestDate}
              rawPriceIsCurrent={rawPriceIsCurrent}
            />
          ))}

        {!loading && !error && index && (
          <Notice tone="info">
            {index.disclaimer} {index.labour_energy_note}
          </Notice>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#DFEBE3] bg-white p-4 shadow-soft">
          <div className="flex items-center gap-2 text-xs text-[#4F7360]">
            <Factory className="h-4 w-4 text-[#17834A]" />
            <span>
              Need a buyer or a processing partner? The industry directory lists registered
              processors; verification status is shown on each profile.
            </span>
          </div>
          <Button variant="secondary" onClick={() => navigate('/industry-connect')}>
            Open industry connect
          </Button>
        </div>
      </section>
    </div>
  );
};
