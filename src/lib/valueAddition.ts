import type {
  ValueAdditionPathwayDetailResponse,
  ValueAdditionProductCard,
} from '../services/api';

export type QualityGrade = 'A' | 'B' | 'C' | 'mixed';
export type FacilityAccess = 'available' | 'own' | 'none';

export interface RecommendationInputs {
  cropName: string;
  grade: QualityGrade;
  quantityKg: number;
  harvestDate: string;
  facility: FacilityAccess;
  today?: Date;
}

export interface RecommendationFactor {
  key: 'grade' | 'facility' | 'freshness' | 'scale';
  label: string;
  detail: string;
  delta: number;
}

export interface ProductRecommendation {
  product: ValueAdditionProductCard;
  pathway: ValueAdditionPathwayDetailResponse | null;
  score: number;
  factors: RecommendationFactor[];
  description: string;
  why: string;
  rawMaterials: string;
  steps: string[];
  equipment: string[];
  storagePackaging: string;
  safety: string;
  inputOutputNote: string;
  isVerifiedPathway: boolean;
}

type ProductFamily = 'puree' | 'paste' | 'sauce' | 'dry' | 'wet' | 'processed';

const FAMILY_BASE_SCORE: Record<ProductFamily, number> = {
  puree: 62,
  paste: 64,
  sauce: 66,
  dry: 58,
  wet: 60,
  processed: 60,
};

/**
 * Transparent heuristics, not a trained model. Each number is a hand-written fit adjustment so the
 * page can explain every point. No market demand, price or profit is inferred.
 */
const GRADE_FIT: Record<QualityGrade, Record<ProductFamily, number>> = {
  A: { puree: 10, paste: 10, sauce: 12, dry: 6, wet: 10, processed: 8 },
  B: { puree: 8, paste: 8, sauce: 6, dry: 10, wet: 8, processed: 8 },
  C: { puree: 2, paste: 4, sauce: -8, dry: 12, wet: 2, processed: 4 },
  mixed: { puree: 4, paste: 4, sauce: 0, dry: 8, wet: 4, processed: 4 },
};

const FACILITY_FIT: Record<FacilityAccess, Record<ProductFamily, number>> = {
  available: { puree: 6, paste: 6, sauce: 6, dry: 4, wet: 6, processed: 4 },
  own: { puree: 8, paste: 8, sauce: 8, dry: 6, wet: 8, processed: 6 },
  none: { puree: -10, paste: -10, sauce: -8, dry: 8, wet: -10, processed: -6 },
};

const FRESHNESS_FIT: Record<'fresh' | 'short' | 'old' | 'unknown', Record<ProductFamily, number>> = {
  fresh: { puree: 5, paste: 4, sauce: 5, dry: 2, wet: 5, processed: 3 },
  short: { puree: 2, paste: 5, sauce: 3, dry: 6, wet: 2, processed: 4 },
  old: { puree: -8, paste: 0, sauce: -6, dry: 10, wet: -8, processed: -4 },
  unknown: { puree: 0, paste: 0, sauce: 0, dry: 0, wet: 0, processed: 0 },
};

const SCALE_FIT: Record<'small' | 'medium' | 'large' | 'veryLarge', Record<ProductFamily, number>> = {
  small: { puree: -6, paste: -8, sauce: -4, dry: 4, wet: -6, processed: -3 },
  medium: { puree: 2, paste: 2, sauce: 2, dry: 2, wet: 2, processed: 2 },
  large: { puree: 4, paste: 6, sauce: 4, dry: 3, wet: 4, processed: 4 },
  veryLarge: { puree: 6, paste: 8, sauce: 4, dry: 4, wet: 6, processed: 4 },
};

const TOMATO_EQUIPMENT: Record<string, string[]> = {
  tomato_puree: [
    'Crusher / mash heater',
    'Pulper',
    'Vacuum evaporator',
    'Tubular pasteurizer',
    'Aseptic filler',
  ],
  tomato_paste: [
    'Hot / cold break line',
    'Multi-effect vacuum evaporator',
    'UHT sterilizer',
    'Aseptic filler',
  ],
  tomato_ketchup: [
    'Steam-jacketed kettle or tubular heater',
    'Mixer',
    'Bottle filler / capper',
  ],
  dried_tomato: [
    'Slicer / halver',
    'Blancher or brine dip',
    'Solar tunnel or tray dryer',
    'Moisture meter',
    'Vacuum sealer',
  ],
};

const TOMATO_RAW_MATERIALS: Record<string, string> = {
  tomato_puree: 'Tomatoes; salt max 3%; citric or malic acid as permitted',
  tomato_paste: 'Tomatoes; citric acid or lemon juice as permitted',
  tomato_ketchup: 'Tomato solids; sugar, vinegar, salt and spices; sodium benzoate ≤750 ppm',
  dried_tomato: 'Tomatoes; salt ≤8% or KMS ≤2000 ppm only where used',
};

const TOMATO_SAFETY: Record<string, string> = {
  tomato_puree: 'FSSAI 2.3.14: ≥9°Bx, acidity ≥0.4%, no artificial colour; Howard mold limit applies.',
  tomato_paste: 'FSSAI 2.3.14: ≥25°Bx, acidity ≥1.2%, commercially sterile; Howard mold limit applies.',
  tomato_ketchup: 'FSSAI 2.3.27: ≥25°Bx, acidity ≥1.0%, benzoate ≤750 ppm; mold and yeast limits apply.',
  dried_tomato: 'FSSAI 2.3.36: moisture ≤8% (powder ≤5%), aw ≤0.60; pathogen limits and hygienic sealing apply.',
};

const TOMATO_INPUT_OUTPUT: Record<string, string> = {
  tomato_puree:
    'Mass balance depends on the incoming tomato Brix and the 9°Bx target. The source does not state a fixed commercial recovery rate.',
  tomato_paste:
    'Source-stated theoretical basis: about 5.5–6.5 kg fresh tomato per 1 kg paste, depending on Brix and pomace loss. This is not a batch guarantee.',
  tomato_ketchup:
    'The verified standard is a formulation (tomato solids plus permitted sugar, vinegar and spices). There is no universal fresh-to-finished ratio.',
  dried_tomato:
    'Source-stated theoretical basis: about 14:1–18:1 fresh-to-dried weight, depending on initial dry matter. This is not a batch guarantee.',
};

function familyFor(product: ValueAdditionProductCard): ProductFamily {
  const name = `${product.product_id} ${product.product_name}`.toLowerCase();
  const category = (product.product_category || '').toLowerCase();
  if (name.includes('ketchup') || name.includes('sauce')) return 'sauce';
  if (name.includes('paste')) return 'paste';
  if (name.includes('puree') || name.includes('pulp')) return 'puree';
  if (
    name.includes('dried') ||
    name.includes('dehydrated') ||
    name.includes('powder') ||
    name.includes('flour') ||
    name.includes('starch') ||
    name.includes('semolina') ||
    name.includes('grits') ||
    name.includes('bran') ||
    category.includes('dried') ||
    category.includes('dehydrated') ||
    category.includes('powder') ||
    category.includes('flour')
  ) {
    return 'dry';
  }
  if (
    name.includes('juice') ||
    name.includes('beverage') ||
    name.includes('frozen') ||
    category.includes('beverage') ||
    category.includes('frozen')
  ) {
    return 'wet';
  }
  return 'processed';
}

function findPathway(
  product: ValueAdditionProductCard,
  pathways: ValueAdditionPathwayDetailResponse[],
): ValueAdditionPathwayDetailResponse | null {
  const name = `${product.product_id} ${product.product_name}`.toLowerCase();
  for (const pathway of pathways) {
    const target = pathway.target_product.toLowerCase();
    if (name.includes('ketchup') && target.includes('ketchup')) return pathway;
    if (name.includes('paste') && target === 'paste') return pathway;
    if (name.includes('puree') && target === 'puree') return pathway;
    if ((name.includes('dried') || name.includes('powder')) && target.includes('dried')) {
      return pathway;
    }
    if (target === product.product_name.toLowerCase()) return pathway;
  }
  return null;
}

function daysAfterHarvest(harvestDate: string, today: Date): number | null {
  if (!harvestDate) return null;
  const harvest = new Date(`${harvestDate}T00:00:00`);
  if (Number.isNaN(harvest.getTime())) return null;
  const end = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  const start = new Date(harvest.getFullYear(), harvest.getMonth(), harvest.getDate());
  return Math.round((end.getTime() - start.getTime()) / 86_400_000);
}

function freshnessBand(days: number | null): 'fresh' | 'short' | 'old' | 'unknown' {
  if (days === null) return 'unknown';
  if (days <= 2) return 'fresh';
  if (days <= 7) return 'short';
  return 'old';
}

function scaleBand(quantityKg: number): 'small' | 'medium' | 'large' | 'veryLarge' {
  if (quantityKg < 50) return 'small';
  if (quantityKg <= 500) return 'medium';
  if (quantityKg <= 5000) return 'large';
  return 'veryLarge';
}

function gradeLabel(grade: QualityGrade): string {
  return grade === 'mixed' ? 'mixed-grade' : `Grade ${grade}`;
}

function facilityLabel(facility: FacilityAccess): string {
  if (facility === 'own') return 'own processing setup';
  if (facility === 'none') return 'no facility arranged yet';
  return 'a nearby/shared processing facility';
}

function freshnessLabel(days: number | null): string {
  if (days === null) return 'harvest date not provided';
  if (days < 0) return 'planned future harvest';
  if (days === 0) return 'harvested today';
  return `harvested ${days} day${days === 1 ? '' : 's'} ago`;
}

function scaleLabel(quantityKg: number): string {
  return `${quantityKg.toLocaleString('en-IN')} kg batch`;
}

function productDescription(product: ValueAdditionProductCard): string {
  const id = product.product_id;
  if (id === 'tomato_puree') return 'Tomato pulp, heat-treated and packed for later use.';
  if (id === 'tomato_paste') return 'Concentrated tomato solids made by evaporating pulp.';
  if (id === 'tomato_ketchup') {
    return 'Tomato sauce made with permitted vinegar, sugar, salt and spices.';
  }
  if (id === 'dried_tomato') return 'Sliced or halved tomato dehydrated to a shelf-stable product.';
  return `${product.product_category} made by ${product.processing_method.toLowerCase()}.`;
}

function clampScore(value: number): number {
  return Math.max(35, Math.min(96, Math.round(value)));
}

export function buildRecommendations(
  products: ValueAdditionProductCard[],
  pathways: ValueAdditionPathwayDetailResponse[],
  inputs: RecommendationInputs,
): ProductRecommendation[] {
  const today = inputs.today ?? new Date();
  const days = daysAfterHarvest(inputs.harvestDate, today);
  const fresh = freshnessBand(days);
  const scale = scaleBand(inputs.quantityKg);

  const recommendations = products.map((product) => {
    const family = familyFor(product);
    const pathway = findPathway(product, pathways);
    const gradeDelta = GRADE_FIT[inputs.grade][family];
    const facilityDelta = FACILITY_FIT[inputs.facility][family];
    const freshnessDelta = FRESHNESS_FIT[fresh][family];
    const scaleDelta = SCALE_FIT[scale][family];
    const score = clampScore(
      FAMILY_BASE_SCORE[family] + gradeDelta + facilityDelta + freshnessDelta + scaleDelta,
    );

    const factors: RecommendationFactor[] = [
      {
        key: 'grade',
        label: `${gradeLabel(inputs.grade)} fruit`,
        detail:
          gradeDelta > 0
            ? 'This grade favours the product under the rule-based rubric.'
            : 'This grade is a weaker fit under the rule-based rubric.',
        delta: gradeDelta,
      },
      {
        key: 'facility',
        label: facilityLabel(inputs.facility),
        detail:
          facilityDelta > 0
            ? 'Facility access supports this processing route.'
            : 'Facility access is a constraint for this route.',
        delta: facilityDelta,
      },
      {
        key: 'freshness',
        label: freshnessLabel(days),
        detail:
          freshnessDelta > 0
            ? 'The harvest timing favours this route.'
            : 'The harvest timing weakens this route.',
        delta: freshnessDelta,
      },
      {
        key: 'scale',
        label: scaleLabel(inputs.quantityKg),
        detail:
          scaleDelta > 0
            ? 'The batch size fits this route under the rubric.'
            : 'The batch size is a weaker fit for this route.',
        delta: scaleDelta,
      },
    ];

    const positive = factors.filter((factor) => factor.delta > 0);
    const whyParts = positive.slice(0, 4).map((factor) => factor.label);
    const why = whyParts.length
      ? `Fits ${whyParts.join(', ')}.`
      : 'No strong positive fit under this rubric; ranked lower for these inputs.';

    const verified = Boolean(pathway);
    const rawMaterials =
      TOMATO_RAW_MATERIALS[product.product_id] ??
      `${product.required_raw_material} (${product.required_raw_material_grade})`;
    const equipment =
      TOMATO_EQUIPMENT[product.product_id] ??
      (product.equipment.length ? product.equipment : ['Not specified in the verified catalogue']);
    const safety =
      TOMATO_SAFETY[product.product_id] ??
      'Follow FSSAI/local food-safety requirements; verify shelf-life, labelling and process controls with a food technologist.';
    const inputOutputNote =
      TOMATO_INPUT_OUTPUT[product.product_id] ??
      product.conversion_ratio_note ??
      'No verified conversion ratio is available.';

    return {
      product,
      pathway,
      score,
      factors,
      description: productDescription(product),
      why,
      rawMaterials,
      steps: product.processing_stages.length
        ? product.processing_stages
        : ['Processing steps are not specified in the verified catalogue'],
      equipment,
      storagePackaging: `${product.packaging_options.join(', ')} · ${product.storage_requirements}`,
      safety,
      inputOutputNote,
      isVerifiedPathway: verified,
    };
  });

  return recommendations.sort((a, b) => {
    if (b.score !== a.score) return b.score - a.score;
    return a.product.product_name.localeCompare(b.product.product_name);
  });
}
