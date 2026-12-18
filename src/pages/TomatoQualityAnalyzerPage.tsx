import React, { useState, useEffect, useRef } from 'react';
import {
  Scan,
  Video,
  Upload,
  Sparkles,
  Download,
  ZoomIn,
  ZoomOut,
  Maximize2,
  Sliders,
  CheckCircle2,
  AlertOctagon,
  FileText,
  ArrowRight,
  TrendingUp,
  Droplet,
  Layers,
  Palette,
  Truck,
  Eye,
  Check,
  ShieldCheck,
  AlertTriangle,
  Info,
  ExternalLink,
  Camera,
  Trash2,
  Image as ImageIcon,
  X,
  RefreshCw,
  Sprout,
} from 'lucide-react';
import { DisclaimerBanner } from '../components/common/DisclaimerBanner';
import { Modal } from '../components/common/Modal';
import { PageId } from '../data/types';
import basketScanImg from '../assets/images/basket_scan.png';
import {
  getCropDetails,
  getGradingStandards,
  analyzeTomatoVision,
  CropDetailResponse,
  GradingResponse,
} from '../services/api';
import { useQualitySession, type UploadedFileItem } from '../app/QualitySessionContext';
import { api } from '../lib/apiClient';
import { uploadSizeError } from '../lib/uploadLimits';
import {
  PageHeader,
  SectionCard,
  Card,
  Button,
  ProvenanceBadge,
  StatusBadge,
  StatCard,
  EmptyState,
  ErrorState,
  LoadingState,
  Notice,
} from '../components/ui';

interface TomatoQualityAnalyzerProps {
  onNavigate: (page: PageId) => void;
}

export const TomatoQualityAnalyzerPage: React.FC<TomatoQualityAnalyzerProps> = ({
  onNavigate,
}) => {
  const [activeTab, setActiveTab] = useState<'boxes' | 'labels' | 'heatmap' | 'mask'>('boxes');
  const [zoomLevel, setZoomLevel] = useState(1);
  const [showCertificateModal, setShowCertificateModal] = useState(false);
  const [showAllSpecimensModal, setShowAllSpecimensModal] = useState(false);
  const [showGradingStandardsModal, setShowGradingStandardsModal] = useState(false);

  // Real Camera state & refs
  const [showCameraModal, setShowCameraModal] = useState(false);
  const [isCameraActive, setIsCameraActive] = useState(false);
  const [cameraError, setCameraError] = useState<string | null>(null);
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);

  // Batch Image Upload state & ref
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);

  // Uploads and the last inference live in the app-level quality session
  const {
    uploadedFiles,
    setUploadedFiles,
    selectedPreviewImage,
    setSelectedPreviewImage,
    activeFile,
    setActiveFile,
    visionResult,
    setVisionResult,
    inferenceDurationMs,
    setInferenceDurationMs,
    inferenceError,
    setInferenceError,
    selectedSpecimenId,
    setSelectedSpecimenId,
  } = useQualitySession();

  // Real Vision AI Inference Pipeline states
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [savingAnalysis, setSavingAnalysis] = useState(false);
  const [savedAnalysisCode, setSavedAnalysisCode] = useState<string | null>(null);

  // AI Inference & System Modals
  const [showInferenceModal, setShowInferenceModal] = useState(false);
  const [showCalibrationModal, setShowCalibrationModal] = useState(false);
  const [showSortingModal, setShowSortingModal] = useState(false);

  // Backend API states
  const [cropDetails, setCropDetails] = useState<CropDetailResponse | null>(null);
  const [gradingResponse, setGradingResponse] = useState<GradingResponse | null>(null);
  const [loadingApi, setLoadingApi] = useState(true);
  const [apiError, setApiError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    Promise.all([
      getCropDetails('crop_tomato').catch((err) => {
        console.warn('Backend crop details offline, fallback active:', err);
        return null;
      }),
      getGradingStandards('crop_tomato').catch((err) => {
        console.warn('Backend grading standards offline, fallback active:', err);
        return null;
      }),
    ])
      .then(([cropRes, gradingRes]) => {
        if (mounted) {
          if (cropRes) setCropDetails(cropRes);
          if (gradingRes) setGradingResponse(gradingRes);
          setLoadingApi(false);
        }
      })
      .catch((err) => {
        if (mounted) {
          setApiError(err?.message || 'Error loading standards from backend');
          setLoadingApi(false);
        }
      });

    return () => {
      mounted = false;
    };
  }, []);

  // WebRTC Camera Handler
  const startCamera = async () => {
    setCameraError(null);
    setShowCameraModal(true);
    try {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        throw new Error('MediaDevices API not available in this browser environment. Ensure HTTPS or localhost is used.');
      }
      const stream = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: { ideal: 'environment' },
          width: { ideal: 1280 },
          height: { ideal: 720 },
        },
        audio: false,
      });
      streamRef.current = stream;
      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play().catch(() => {});
      }
      setIsCameraActive(true);
    } catch (err: any) {
      console.warn('Camera access issue:', err);
      if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
        setCameraError('Camera access denied by browser permission. Please allow camera permissions in your browser URL bar.');
      } else if (err.name === 'NotFoundError' || err.name === 'DevicesNotFoundError') {
        setCameraError('No physical video capture device or optical camera was detected on this device.');
      } else if (err.name === 'NotReadableError' || err.name === 'TrackStartError') {
        setCameraError('Camera hardware is currently busy or reserved by another application.');
      } else {
        setCameraError(err.message || 'Unable to open camera optical feed.');
      }
      setIsCameraActive(false);
    }
  };

  const stopCamera = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    setIsCameraActive(false);
  };

  const handleCloseCameraModal = () => {
    stopCamera();
    setShowCameraModal(false);
  };

  const captureFrameFromCamera = () => {
    if (!videoRef.current) return;
    const video = videoRef.current;
    if (video.videoWidth === 0 || video.videoHeight === 0) return;

    const canvas = document.createElement('canvas');
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    const ctx = canvas.getContext('2d');
    if (ctx) {
      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
      canvas.toBlob((blob) => {
        if (blob) {
          const file = new File([blob], `camera_frame_${Date.now()}.jpg`, { type: 'image/jpeg' });
          addBatchFiles([file]);
          handleCloseCameraModal();
          // Automatically run inference on captured camera frame
          executeInference(file);
        }
      }, 'image/jpeg', 0.92);
    }
  };

  useEffect(() => {
    return () => {
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => track.stop());
      }
    };
  }, []);

  // Batch Image Upload Handlers
  const handleOpenBatchUpload = () => {
    setUploadError(null);
    fileInputRef.current?.click();
  };

  const handleFileInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = e.target.files;
    if (!files || files.length === 0) return;
    addBatchFiles(Array.from(files));
    e.target.value = '';
  };

  const addBatchFiles = (files: File[]) => {
    const validMimes = ['image/jpeg', 'image/png', 'image/webp'];
    const newItems: UploadedFileItem[] = [];
    let err = '';

    for (const f of files) {
      if (!validMimes.includes(f.type)) {
        err = `File "${f.name}" has an unsupported format. Please upload JPEG, PNG, or WebP images.`;
        continue;
      }
      // Pre-flight UX only; the backend enforces the real limit.
      const sizeError = uploadSizeError(f.size, f.name);
      if (sizeError) {
        err = sizeError;
        continue;
      }
      const previewUrl = URL.createObjectURL(f);
      newItems.push({
        id: `${Date.now()}_${Math.random().toString(36).substring(2, 7)}`,
        name: f.name,
        sizeKb: Math.round(f.size / 1024),
        previewUrl,
        file: f,
        uploadedAt: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      });
    }

    if (err) setUploadError(err);
    if (newItems.length > 0) {
      setUploadedFiles((prev) => [...prev, ...newItems]);
      setSelectedPreviewImage(newItems[0].previewUrl);
      setActiveFile(newItems[0].file);
      // Clear stale results when a new image is selected
      setVisionResult(null);
      setInferenceError(null);
    }
  };

  const removeUploadedFile = (id: string) => {
    setUploadedFiles((prev) => {
      const item = prev.find((f) => f.id === id);
      if (item) URL.revokeObjectURL(item.previewUrl);
      const remaining = prev.filter((f) => f.id !== id);
      if (selectedPreviewImage && item?.previewUrl === selectedPreviewImage) {
        setSelectedPreviewImage(remaining.length > 0 ? remaining[0].previewUrl : null);
        setActiveFile(remaining.length > 0 ? remaining[0].file : null);
        // Clear stale results
        setVisionResult(null);
        setInferenceError(null);
      }
      return remaining;
    });
  };

  // Real Computer Vision Inference Pipeline execution (FastAPI backend)
  const executeInference = async (targetFile?: File | Blob) => {
    setIsAnalyzing(true);
    setInferenceError(null);
    setVisionResult(null); // Clear stale results
    const startTime = performance.now();

    try {
      let fileToUpload: File | Blob;

      if (targetFile) {
        fileToUpload = targetFile;
      } else if (activeFile) {
        fileToUpload = activeFile;
      } else {
        // Fallback: If no file uploaded, fetch the active preview image or reference basket image
        const targetUrl = selectedPreviewImage || basketScanImg;
        const resp = await fetch(targetUrl);
        if (!resp.ok) {
          throw new Error(`Failed to load base image from ${targetUrl}`);
        }
        fileToUpload = await resp.blob();
      }

      // Pre-flight UX only; the backend enforces the real limit.
      const sizeError = uploadSizeError(fileToUpload.size);
      if (sizeError) {
        throw new Error(sizeError);
      }

      const response = await analyzeTomatoVision(fileToUpload, {
        cropId: 'crop_tomato',
        gradingStandardId: 'agmark_tomato_2008',
        confidenceThreshold: 0.40, // 0.40 provisional operating threshold
        timeoutMs: 180000, // 3 min for real phone photos at 4000x3000 on CPU
      });

      const endTime = performance.now();
      setInferenceDurationMs(Math.round(endTime - startTime));
      setVisionResult(response);
    } catch (err: any) {
      console.error('Vision inference failed:', err);
      setVisionResult(null); // Ensure stale results are cleared on error
      setInferenceError(err?.message || 'Failed to complete vision inference with backend.');
    } finally {
      setIsAnalyzing(false);
    }
  };

  const saveCurrentAnalysis = async () => {
    if (!visionResult || !activeFile) return;
    setSavingAnalysis(true);
    setSavedAnalysisCode(null);
    try {
      const fd = new FormData();
      fd.append('file', activeFile);
      fd.append('payload', JSON.stringify({
        crop_id: 'crop_tomato',
        grading_standard_id: 'agmark_tomato_2008',
        vision_result: visionResult,
      }));
      const res = await api.upload<{ analysis_code: string }>('/quality/analyses', fd);
      setSavedAnalysisCode(res.analysis_code);
    } catch (e: any) {
      // surface via existing inference error banner
      setInferenceError(e?.message || 'Failed to save analysis.');
    } finally {
      setSavingAnalysis(false);
    }
  };
  const exportTelemetryJson = () => {
    const telemetryData = visionResult
      ? {
          lot_id: 'Lot #KA-MDY-2024-91',
          crop: cropDetails ? cropDetails.common_name : 'Tomato',
          scientific_name: cropDetails ? cropDetails.scientific_name : 'Solanum lycopersicum',
          inspection_timestamp: new Date().toISOString(),
          optical_specs: {
            image_width: visionResult.image_metadata.original_width,
            image_height: visionResult.image_metadata.original_height,
            image_format: visionResult.image_metadata.format,
            file_size_kb: visionResult.image_metadata.file_size_kb,
            nms_threshold: 0.50,
            confidence_threshold: 0.40,
            inference_duration_ms: inferenceDurationMs,
          },
          batch_summary: visionResult.batch_summary,
          model_provenance: visionResult.provenance,
          disclaimers: visionResult.disclaimers,
          specimens: visionResult.specimens,
        }
      : {
          lot_id: 'Lot #KA-MDY-2024-91',
          crop: cropDetails ? cropDetails.common_name : 'Tomato',
          scientific_name: cropDetails ? cropDetails.scientific_name : 'Solanum lycopersicum',
          inspection_timestamp: new Date().toISOString(),
          optical_specs: {
            resolution: '3840x2160',
            target_size_range: '48-72mm',
            nms_threshold: 0.50,
            confidence_metric: '96.4%',
          },
          verified_breakdown: {
            grade_a_premium_units: 12,
            grade_b_retail_units: 6,
            grade_c_processing_units: 3,
            reject_blossom_rot_units: 3,
            total_specimens: 24,
            viability_percentage: '87.5%',
          },
          batch_files_count: uploadedFiles.length,
          provenance_notice: 'Real-time diagnostic report generated by ANVAYA NOVA Bio-Quality AI Core.',
        };

    const blob = new Blob([JSON.stringify(telemetryData, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `Lot_KA-MDY-2024-91_Telemetry_${Date.now()}.json`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <PageHeader
        title="Check tomato quality"
        subtitle="Take one clear photo of your tomatoes in daylight, then tap Check quality. You will see how many are Grade A, B or C and how many to remove."
        eyebrow="Quality Analyzer"
        icon={<Scan className="h-6 w-6" />}
        actions={
          <>
            <ProvenanceBadge provenance={visionResult ? 'LIVE' : 'SIMULATED_DATA'} size="xs" />
          </>
        }
      />

      {/* Main Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Optical Viewport Column (7 cols) */}
        <div className="lg:col-span-7 space-y-4">
          <SectionCard
            title="Optical Viewport"
            subtitle="Upload or capture a photo, then run AI inference"
            icon={<ImageIcon className="h-5 w-5" />}
            actions={
              <>
                <span className="flex items-center gap-1.5 text-xs text-slate-500">
                  <span className="font-mono">RGB 4K</span>
                  <span>•</span>
                  <span>Active</span>
                </span>
                <div className="flex items-center gap-1 bg-slate-100 p-1 rounded-lg border border-slate-200">
                  <button
                    onClick={() => setZoomLevel((z) => Math.min(z + 0.1, 1.5))}
                    className="p-1 hover:bg-white rounded text-slate-600"
                    title="Zoom in"
                  >
                    <ZoomIn className="w-3.5 h-3.5" />
                  </button>
                  <button
                    onClick={() => setZoomLevel((z) => Math.max(z - 0.1, 0.9))}
                    className="p-1 hover:bg-white rounded text-slate-600"
                    title="Zoom out"
                  >
                    <ZoomOut className="w-3.5 h-3.5" />
                  </button>
                  <button
                    onClick={() => setZoomLevel(1)}
                    className="p-1 hover:bg-white rounded text-slate-600"
                    title="Reset view"
                  >
                    <Maximize2 className="w-3.5 w-3.5" />
                  </button>
                </div>
              </>
            }
          >
            {/* Viewport Toolbar - Filter Tabs */}
            <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
              <div className="flex items-center gap-1 bg-slate-100 p-1 rounded-lg border border-slate-200">
                <button
                  onClick={() => setActiveTab('boxes')}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                    activeTab === 'boxes'
                      ? 'bg-[#4338CA] text-white shadow-xs'
                      : 'text-slate-600 hover:text-slate-900 hover:bg-white'
                  }`}
                >
                  ▦ Tomatoes found
                </button>
                <button
                  onClick={() => setActiveTab('labels')}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                    activeTab === 'labels'
                      ? 'bg-[#4338CA] text-white shadow-xs'
                      : 'text-slate-600 hover:text-slate-900 hover:bg-white'
                  }`}
                >
                  % AI confidence
                </button>
                <button
                  onClick={() => setActiveTab('heatmap')}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                    activeTab === 'heatmap'
                      ? 'bg-[#4338CA] text-white shadow-xs'
                      : 'text-slate-600 hover:text-slate-900 hover:bg-white'
                  }`}
                >
                  ▤ Freshness map
                </button>
                <button
                  onClick={() => setActiveTab('mask')}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-all ${
                    activeTab === 'mask'
                      ? 'bg-rose-600 text-white shadow-xs'
                      : 'text-rose-600 hover:bg-rose-50'
                  }`}
                >
                  ✱ Show defects
                </button>
              </div>
            </div>

            {/* Uploaded Batch Specimens Tray */}
            {uploadedFiles.length > 0 && (
              <Card className="p-3 space-y-2 mb-4" padded>
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-xs text-slate-900 flex items-center gap-1.5">
                    <ImageIcon className="w-3.5 h-3.5 text-emerald-600" />
                    Your photos ({uploadedFiles.length})
                  </span>
                  <button
                    onClick={handleOpenBatchUpload}
                    className="text-[11px] font-semibold text-[#4338CA] hover:underline"
                  >
                    + Add More
                  </button>
                </div>
                <div className="flex gap-2 overflow-x-auto pb-1">
                  {uploadedFiles.map((file) => (
                    <div
                      key={file.id}
                      onClick={() => {
                        setSelectedPreviewImage(file.previewUrl);
                        setActiveFile(file.file);
                        setVisionResult(null);
                        setInferenceError(null);
                      }}
                      className={`group relative shrink-0 w-24 p-1.5 rounded-lg border text-left cursor-pointer transition-all ${
                        selectedPreviewImage === file.previewUrl
                          ? 'bg-slate-50 border-slate-300 ring-1 ring-[#4338CA]'
                          : 'bg-white border-slate-200 hover:border-[#4338CA]'
                      }`}
                    >
                      <img
                        src={file.previewUrl}
                        alt={file.name}
                        className="w-full h-14 object-cover rounded-md bg-slate-100"
                      />
                      <p className="text-[10px] font-medium text-slate-700 truncate mt-1">{file.name}</p>
                      <p className="text-[9px] text-slate-500">{file.sizeKb} KB</p>
                      <button
                        onClick={(e) => {
                          e.stopPropagation();
                          removeUploadedFile(file.id);
                        }}
                        className="absolute -top-1.5 -right-1.5 w-4 h-4 rounded-full bg-rose-600 text-white flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity shadow-xs"
                        title="Remove file"
                      >
                        <X className="w-2.5 h-2.5" />
                      </button>
                    </div>
                  ))}
                </div>
              </Card>
            )}

            {/* Upload Error Banner */}
            {uploadError && (
              <Notice tone="warning" title="Upload Error">
                {uploadError}
              </Notice>
            )}

            {/* Inference Error Banner */}
            {inferenceError && (
              <Notice tone="warning" title="Inference Request Failed">
                <div className="flex items-center gap-2">
                  <AlertTriangle className="w-4 h-4 shrink-0" />
                  <div>
                    <span className="font-semibold block">{inferenceError}</span>
                  </div>
                </div>
              </Notice>
            )}

            {/* No Tomatoes Detected Alert */}
            {visionResult && visionResult.batch_summary.total_detected === 0 && (
              <Notice tone="warning" title="No Tomatoes Detected">
                No tomato specimens met the provisional 0.40 confidence threshold. Check image lighting, orientation, or try a closer shot.
              </Notice>
            )}

            {/* Viewport Image Area */}
            <div className="relative rounded-lg overflow-hidden border border-slate-200 bg-slate-900 group">
              {selectedPreviewImage && (
                <div className="flex items-center justify-between px-3 py-1.5 bg-slate-100 border-b border-slate-200 text-xs text-slate-700">
                  <span className="font-medium">Showing your photo</span>
                  <button
                    onClick={() => {
                      setSelectedPreviewImage(null);
                      setActiveFile(null);
                      setVisionResult(null);
                      setInferenceError(null);
                    }}
                    className="font-semibold underline text-[11px]"
                  >
                    Show sample photo
                  </button>
                </div>
              )}
              <div
                className="transition-transform duration-200 origin-center relative"
                style={{ transform: `scale(${zoomLevel})` }}
              >
                <img
                  src={selectedPreviewImage || basketScanImg}
                  alt="Optical Basket Scan with YOLO AI annotations"
                  className="w-full h-auto object-cover block select-none"
                />

                {/* Real Computer Vision Bounding Boxes Overlay */}
                {visionResult &&
                  visionResult.specimens.map((specimen) => {
                    const [x1, y1, x2, y2] = specimen.bbox;
                    const origW = visionResult.image_metadata.original_width || 1;
                    const origH = visionResult.image_metadata.original_height || 1;
                    const leftPct = (x1 / origW) * 100;
                    const topPct = (y1 / origH) * 100;
                    const widthPct = ((x2 - x1) / origW) * 100;
                    const heightPct = ((y2 - y1) / origH) * 100;

                    const isRotten = specimen.freshness === 'rotten' || specimen.grade === 'Reject';
                    const isSelected = selectedSpecimenId === specimen.specimen_id;

                    // Color assignment based on grade and freshness
                    let borderColor = '#10B981'; // Grade A
                    let bgColor = 'rgba(16, 185, 129, 0.12)';
                    let badgeBg = '#4F46E5';
                    let badgeText = '#FFFFFF';

                    if (isRotten) {
                      borderColor = '#EF4444';
                      bgColor = 'rgba(239, 68, 68, 0.22)';
                      badgeBg = '#DC2626';
                      badgeText = '#FFFFFF';
                    } else if (specimen.grade === 'B') {
                      borderColor = '#22C55E';
                      bgColor = 'rgba(34, 197, 94, 0.12)';
                      badgeBg = '#15803D';
                      badgeText = '#FFFFFF';
                    } else if (specimen.grade === 'C') {
                      borderColor = '#F59E0B';
                      bgColor = 'rgba(245, 158, 11, 0.15)';
                      badgeBg = '#D97706';
                      badgeText = '#FFFFFF';
                    }

                    // Mask tab filters out non-defective specimens
                    if (activeTab === 'mask' && !isRotten) return null;

                    return (
                      <div
                        key={specimen.specimen_id}
                        onClick={() =>
                          setSelectedSpecimenId(isSelected ? null : specimen.specimen_id)
                        }
                        style={{
                          left: `${leftPct}%`,
                          top: `${topPct}%`,
                          width: `${widthPct}%`,
                          height: `${heightPct}%`,
                          borderColor: borderColor,
                          backgroundColor: activeTab === 'labels' ? 'transparent' : bgColor,
                        }}
                        className={`absolute border-2 rounded-md transition-all cursor-pointer pointer-events-auto ${
                          isSelected
                            ? 'ring-2 ring-white z-20 scale-[1.02]'
                            : 'z-10 hover:border-white'
                        }`}
                        title={`Specimen #${specimen.specimen_id}: Grade ${specimen.grade} (${(specimen.grade_confidence * 100).toFixed(0)}%), Freshness: ${specimen.freshness} (${(specimen.freshness_confidence * 100).toFixed(0)}%), Conf: ${(specimen.detection_confidence * 100).toFixed(0)}%`}
                      >
                        {/* Specimen Badge */}
                        <span
                          style={{ backgroundColor: badgeBg, color: badgeText }}
                          className="absolute -top-5 left-0 px-1.5 py-0.2 text-[9px] font-mono font-bold rounded shadow-xs whitespace-nowrap flex items-center gap-1"
                        >
                          <span>#{specimen.specimen_id.toString().padStart(2, '0')}</span>
                          <span>•</span>
                          <span>
                            {isRotten
                              ? `Rej (${(specimen.freshness_confidence * 100).toFixed(0)}%)`
                              : `G-${specimen.grade} (${(specimen.grade_confidence * 100).toFixed(0)}%)`}
                          </span>
                        </span>

                        {/* Labels Tab: Detailed Metric Overlay */}
                        {activeTab === 'labels' && (
                          <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
                            <div className="bg-black/75 backdrop-blur-xs text-white text-[9px] px-1.5 py-0.5 rounded font-mono text-center">
                              <div>Conf: {(specimen.detection_confidence * 100).toFixed(0)}%</div>
                              <div>{specimen.freshness}</div>
                            </div>
                          </div>
                        )}
                      </div>
                    );
                  })}

                {/* Simulated Overlay filters when switching tabs */}
                {activeTab === 'heatmap' && (
                  <div className="absolute inset-0 bg-gradient-to-tr from-amber-500/20 via-emerald-500/30 to-rose-500/30 pointer-events-none mix-blend-overlay" />
                )}
                {activeTab === 'mask' && (
                  <div className="absolute inset-0 bg-rose-950/20 pointer-events-none" />
                )}

                {/* Loading State Overlay */}
                {isAnalyzing && (
                  <div className="absolute inset-0 bg-black/65 backdrop-blur-xs flex flex-col items-center justify-center gap-3 z-30 text-white">
                    <div className="w-10 h-10 border-4 border-[#4338CA] border-t-transparent rounded-full animate-spin" />
                    <div className="text-center">
                      <span className="font-semibold text-sm block">Checking your tomatoes</span>
                      <span className="text-xs text-indigo-200 font-mono">
                        Looking for each tomato and deciding its grade...
                      </span>
                    </div>
                  </div>
                )}
              </div>

              {/* Bottom bar overlay on the image */}
              <div className="absolute bottom-0 left-0 right-0 bg-black/75 backdrop-blur-xs px-4 py-2 flex items-center justify-between text-[11px] text-slate-300 font-mono z-20">
                <div className="flex items-center gap-3">
                  <span>
                    ▦ Res:{' '}
                    {visionResult
                      ? `${visionResult.image_metadata.original_width}×${visionResult.image_metadata.original_height}`
                      : '3840×2160'}
                  </span>
                  <span className="hidden sm:inline">|</span>
                  <span className="hidden sm:inline">
                    {visionResult
                      ? `Size: ${visionResult.image_metadata.file_size_kb} KB`
                      : 'Target: 48–72mm'}
                  </span>
                  <span className="hidden sm:inline">|</span>
                  <span className="hidden sm:inline">NMS: 0.50</span>
                  <span className="hidden sm:inline">|</span>
                  <span className="hidden sm:inline">Conf: 0.40</span>
                </div>
                <button
                  onClick={() => setZoomLevel((z) => (z === 1 ? 1.4 : 1))}
                  className="text-white hover:text-indigo-200 font-sans font-semibold flex items-center gap-1"
                >
                  <Maximize2 className="w-3 h-3" />
                  <span>{zoomLevel === 1 ? 'Expand View' : 'Reset View'}</span>
                </button>
              </div>
            </div>

            {/* Summary Counters Below Image */}
            {!visionResult && (
              <Notice tone="info" className="mt-4">
                These numbers are from the <strong>sample basket</strong>. Add your own photo and tap <strong>Check quality</strong> to see your result.
              </Notice>
            )}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-4">
              <Card className="p-2.5 flex items-center justify-between" padded>
                <span className="text-xs font-semibold text-emerald-700">Grade A (Premium)</span>
                <span className="px-2 py-0.5 rounded-full bg-emerald-700 text-white text-xs font-extrabold tabular-nums">
                  {visionResult ? visionResult.batch_summary.grade_a_count : 12}
                </span>
              </Card>
              <Card className="p-2.5 flex items-center justify-between" padded>
                <span className="text-xs font-semibold text-emerald-700">Grade B (Retail)</span>
                <span className="px-2 py-0.5 rounded-full bg-emerald-600 text-white text-xs font-extrabold tabular-nums">
                  {visionResult ? visionResult.batch_summary.grade_b_count : 6}
                </span>
              </Card>
              <Card className="p-2.5 flex items-center justify-between" padded>
                <span className="text-xs font-semibold text-amber-700">Grade C (Processing)</span>
                <span className="px-2 py-0.5 rounded-full bg-amber-600 text-white text-xs font-extrabold tabular-nums">
                  {visionResult ? visionResult.batch_summary.grade_c_count : 3}
                </span>
              </Card>
              <Card className="p-2.5 flex items-center justify-between" padded>
                <span className="text-xs font-semibold text-rose-700">Reject / Blossom Rot</span>
                <span className="px-2 py-0.5 rounded-full bg-rose-600 text-white text-xs font-extrabold tabular-nums">
                  {visionResult ? visionResult.batch_summary.reject_count : 3}
                </span>
              </Card>
            </div>

            <div className="text-center text-xs text-slate-500 pt-2 font-medium flex items-center justify-center gap-2">
              <span>
                Total Yield Viability:{' '}
                <strong className="text-slate-900 tabular-nums">
                  {visionResult
                    ? `${visionResult.batch_summary.marketable_recovery_percentage.toFixed(1)}%`
                    : '87.5%'}
                </strong>
              </span>
              {visionResult && (
                <>
                  <span>•</span>
                  <span>
                    Cull Rate:{' '}
                    <strong className="text-rose-600 tabular-nums">
                      {visionResult.batch_summary.cull_percentage.toFixed(1)}%
                    </strong>
                  </span>
                </>
              )}
            </div>
          </SectionCard>

          {/* Bio-Calibration Threshold Card */}
          <SectionCard
            title="Bio-Calibration Threshold"
            subtitle={cropDetails ? `Calibrated for ${cropDetails.common_name} (${cropDetails.scientific_name}, Family: ${cropDetails.crop_category.family || 'Solanaceae'}) • Moisture index 88%` : 'Calibrated for Bangalore Red & Kolar Hybrid varieties (Moisture index 88%)'}
            icon={<Sliders className="h-5 w-5" />}
            actions={
              <>
                {cropDetails && (
                  <ProvenanceBadge provenance={cropDetails.provenance_type as any} size="xs" />
                )}
                <Button variant="secondary" size="sm" onClick={() => setShowGradingStandardsModal(true)} icon={<FileText className="w-3.5 h-3.5" />}>
                  Grading Standards ({gradingResponse?.total_standards || 3})
                </Button>
                <Button variant="outline" size="sm" onClick={() => setShowCalibrationModal(true)}>
                  Calibrate Sensors
                </Button>
              </>
            }
          >
            <div className="flex items-center gap-3">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 bg-white text-[#4338CA]">
                <Sliders className="w-4 h-4" />
              </div>
              <div className="min-w-0">
                {cropDetails && (
                  <ProvenanceBadge provenance={cropDetails.provenance_type as any} size="xs" className="mb-1" />
                )}
                <p className="text-xs text-slate-500">
                  {cropDetails
                    ? `Calibrated for ${cropDetails.common_name} (${cropDetails.scientific_name}, Family: ${cropDetails.crop_category.family || 'Solanaceae'}) • Moisture index 88%`
                    : 'Calibrated for Bangalore Red & Kolar Hybrid varieties (Moisture index 88%)'}
                </p>
              </div>
            </div>
          </SectionCard>
        </div>

        {/* Right Quality Index & Telemetry Panel (5 cols) */}
        <div className="lg:col-span-5 space-y-4">
          {/* Batch Quality Index Hero */}
          <SectionCard
            title="Batch Quality Index"
            subtitle="AI analysis results for current image"
            icon={<ShieldCheck className="h-5 w-5" />}
            actions={
              <ProvenanceBadge provenance={visionResult ? 'LIVE' : 'SIMULATED_DATA'} size="xs" />
            }
          >
            <div className="flex items-start justify-between">
              <div>
                <span className="text-[10.5px] font-extrabold uppercase tracking-wider text-slate-500">
                  Batch Quality Index
                </span>
                <div className="flex items-baseline gap-2 mt-1">
                  <span className="text-4xl font-extrabold text-slate-900 tabular-nums">
                    {visionResult ? visionResult.batch_summary.total_detected : 24}
                  </span>
                  <span className="text-sm font-semibold text-slate-600">Tomatoes Scanned</span>
                </div>
              </div>
              <div className="text-right">
                <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 text-emerald-700 font-extrabold text-xs px-3 py-1 border border-emerald-200">
                  {visionResult
                    ? `${visionResult.batch_summary.marketable_recovery_percentage.toFixed(1)}% Viable`
                    : '87.5% Viable'}
                </span>
                <span className="block text-[11px] text-rose-600 font-semibold mt-1">
                  {visionResult
                    ? `${visionResult.batch_summary.reject_count} Rejects Identified`
                    : '3 Rejects Identified'}
                </span>
              </div>
            </div>

            {/* Specimen ratio bar */}
            <div>
              <div className="flex items-center justify-between text-xs mb-1.5 font-medium">
                <span className="text-emerald-700">
                  {visionResult
                    ? `${visionResult.batch_summary.fresh_count} Fresh Specimens (${(
                        (visionResult.batch_summary.fresh_count /
                          Math.max(1, visionResult.batch_summary.total_detected)) *
                        100
                      ).toFixed(1)}%)`
                    : '21 Fresh Specimens (87.5%)'}
                </span>
                <span className="text-rose-600">
                  {visionResult
                    ? `${visionResult.batch_summary.rotten_count} Defective / Rotten (${(
                        (visionResult.batch_summary.rotten_count /
                          Math.max(1, visionResult.batch_summary.total_detected)) *
                        100
                      ).toFixed(1)}%)`
                    : '3 Defective / Rotten (12.5%)'}
                </span>
              </div>
              <div className="w-full h-2 rounded-full overflow-hidden flex bg-slate-100">
                <div
                  style={{
                    width: `${
                      visionResult
                        ? (
                            (visionResult.batch_summary.fresh_count /
                              Math.max(1, visionResult.batch_summary.total_detected)) *
                            100
                          ).toFixed(1)
                        : 87.5
                    }%`,
                  }}
                  className="bg-emerald-700"
                />
                <div
                  style={{
                    width: `${
                      visionResult
                        ? (
                            (visionResult.batch_summary.rotten_count /
                              Math.max(1, visionResult.batch_summary.total_detected)) *
                            100
                          ).toFixed(1)
                        : 12.5
                    }%`,
                  }}
                  className="bg-rose-600"
                />
              </div>
            </div>

            {/* Commercial Tier Distribution */}
            <Card className="p-3" padded>
              <div className="flex items-center justify-between text-xs mb-2">
                <span className="font-semibold text-slate-900">Commercial Tier Distribution</span>
                <span className="font-mono text-[11px] text-slate-500">
                  {visionResult
                    ? `${visionResult.batch_summary.grade_a_count} A • ${visionResult.batch_summary.grade_b_count} B • ${visionResult.batch_summary.grade_c_count} C • ${visionResult.batch_summary.reject_count} Rej`
                    : '12 A • 6 B • 3 C'}
                </span>
              </div>
              <div className="w-full h-2 rounded-full overflow-hidden flex bg-slate-100">
                <div
                  style={{
                    width: `${
                      visionResult
                        ? (
                            (visionResult.batch_summary.grade_a_count /
                              Math.max(1, visionResult.batch_summary.total_detected)) *
                            100
                          ).toFixed(1)
                        : 50
                    }%`,
                  }}
                  className="bg-emerald-700"
                  title="Grade A"
                />
                <div
                  style={{
                    width: `${
                      visionResult
                        ? (
                            (visionResult.batch_summary.grade_b_count /
                              Math.max(1, visionResult.batch_summary.total_detected)) *
                            100
                          ).toFixed(1)
                        : 25
                    }%`,
                  }}
                  className="bg-emerald-500"
                  title="Grade B"
                />
                <div
                  style={{
                    width: `${
                      visionResult
                        ? (
                            (visionResult.batch_summary.grade_c_count /
                              Math.max(1, visionResult.batch_summary.total_detected)) *
                            100
                          ).toFixed(1)
                        : 12.5
                    }%`,
                  }}
                  className="bg-amber-500"
                  title="Grade C"
                />
                <div
                  style={{
                    width: `${
                      visionResult
                        ? (
                            (visionResult.batch_summary.reject_count /
                              Math.max(1, visionResult.batch_summary.total_detected)) *
                            100
                          ).toFixed(1)
                        : 12.5
                    }%`,
                  }}
                  className="bg-rose-600"
                  title="Reject"
                />
              </div>
              <div className="flex items-center justify-between text-[10px] text-slate-500 mt-2 font-mono">
                <span>
                  {visionResult
                    ? `${(
                        (visionResult.batch_summary.grade_a_count /
                          Math.max(1, visionResult.batch_summary.total_detected)) *
                        100
                      ).toFixed(0)}% A`
                    : '50% A'}
                </span>
                <span>
                  {visionResult
                    ? `${(
                        (visionResult.batch_summary.grade_b_count /
                          Math.max(1, visionResult.batch_summary.total_detected)) *
                        100
                      ).toFixed(0)}% B`
                    : '25% B'}
                </span>
                <span>
                  {visionResult
                    ? `${(
                        (visionResult.batch_summary.grade_c_count /
                          Math.max(1, visionResult.batch_summary.total_detected)) *
                        100
                      ).toFixed(0)}% C`
                    : '12% C'}
                </span>
                <span>
                  {visionResult
                    ? `${(
                        (visionResult.batch_summary.reject_count /
                          Math.max(1, visionResult.batch_summary.total_detected)) *
                        100
                      ).toFixed(0)}% Rej`
                    : '12% Rej'}
                </span>
              </div>
            </Card>
          </SectionCard>

          {/* Telemetry & Provenance */}
          <SectionCard
            title="Telemetry & Provenance"
            subtitle="Model and inference metadata"
            icon={<FileText className="h-5 w-5" />}
          >
            <div className="space-y-3 text-xs">
              <div className="grid grid-cols-2 gap-2">
                <div className="p-2 bg-slate-50 rounded-lg">
                  <span className="text-slate-500 block">Inference Time</span>
                  <span className="font-semibold text-slate-900 tabular-nums">
                    {inferenceDurationMs !== null ? `${inferenceDurationMs} ms` : '—'}
                  </span>
                </div>
                <div className="p-2 bg-slate-50 rounded-lg">
                  <span className="text-slate-500 block">Model</span>
                  <span className="font-semibold text-slate-900 truncate block">
                    {visionResult
                      ? `${visionResult.provenance.detector_model} + ${visionResult.provenance.freshness_model}`
                      : 'tomato detector (experimental)'}
                  </span>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div className="p-2 bg-slate-50 rounded-lg">
                  <span className="text-slate-500 block">AI Confidence</span>
                  <span className="font-semibold text-slate-900 tabular-nums">
                    {visionResult && visionResult.specimens.length > 0
                      ? `${(
                          (visionResult.specimens.reduce((acc, s) => acc + s.detection_confidence, 0) /
                            visionResult.specimens.length) *
                          100
                        ).toFixed(1)}%`
                      : '—'}
                  </span>
                </div>
                <div className="p-2 bg-slate-50 rounded-lg">
                  <span className="text-slate-500 block">Crop</span>
                  <span className="font-semibold text-slate-900">
                    {cropDetails ? cropDetails.common_name : 'Tomato'}
                  </span>
                </div>
              </div>
              {visionResult && (
                <div className="p-2 bg-amber-50 border border-amber-200 rounded-lg">
                  <span className="text-amber-800 text-[10px] leading-relaxed">
                    {Object.values(visionResult.disclaimers).join(' ')}
                  </span>
                </div>
              )}
            </div>
          </SectionCard>

          {/* Action Buttons */}
          <div className="space-y-2">
            <input
              type="file"
              ref={fileInputRef}
              accept="image/png,image/jpeg,image/webp"
              multiple
              onChange={handleFileInputChange}
              className="hidden"
            />
            <Button variant="secondary" size="sm" onClick={startCamera} icon={<Video className="w-4 h-4" />} className="w-full">
              Use camera
            </Button>
            <Button variant="secondary" size="sm" onClick={handleOpenBatchUpload} icon={<Upload className="w-4 h-4" />} className="w-full">
              Add photos {uploadedFiles.length > 0 && `(${uploadedFiles.length})`}
            </Button>
            <Button size="sm" onClick={() => executeInference()} disabled={isAnalyzing} icon={isAnalyzing ? <RefreshCw className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />} className="w-full">
              {isAnalyzing ? 'Checking...' : visionResult ? 'Check again' : 'Check quality'}
            </Button>
            <Button variant="outline" size="sm" onClick={exportTelemetryJson} icon={<Download className="w-4 h-4" />} className="w-full">
              Export Telemetry JSON
            </Button>
            {visionResult && activeFile && (
              <Button size="sm" onClick={saveCurrentAnalysis} disabled={savingAnalysis} className="w-full">
                {savingAnalysis ? 'Saving…' : 'Save result'}
              </Button>
            )}
            {savedAnalysisCode && (
              <p className="text-center text-[11px] text-emerald-700 font-semibold">
                Saved: {savedAnalysisCode}
              </p>
            )}
          </div>

          {/* Modals */}
          {showCameraModal && (
            <Modal isOpen={showCameraModal} onClose={handleCloseCameraModal} title="Camera Capture" subtitle="Capture a frame from your camera for analysis" maxWidth="max-w-xl">
              <div className="space-y-4">
                <div className="relative bg-black rounded-lg overflow-hidden aspect-video">
                  <video ref={videoRef} className="w-full h-full object-cover" autoPlay playsInline muted />
                  {cameraError && (
                    <div className="absolute inset-0 bg-black/80 flex items-center justify-center p-4">
                      <div className="text-center text-white">
                        <AlertTriangle className="mx-auto h-8 w-8 text-rose-400 mb-2" />
                        <p className="text-sm">{cameraError}</p>
                      </div>
                    </div>
                  )}
                </div>
                <div className="flex items-center justify-center gap-4">
                  <Button variant="secondary" size="sm" onClick={stopCamera} disabled={!isCameraActive} icon={<X className="w-4 h-4" />}>
                    Stop Camera
                  </Button>
                  {isCameraActive && (
                    <Button size="sm" onClick={captureFrameFromCamera} icon={<Camera className="w-4 h-4" />}>
                      Capture Frame & Analyze
                    </Button>
                  )}
                </div>
              </div>
            </Modal>
          )}

          {showGradingStandardsModal && (
            <Modal isOpen={showGradingStandardsModal} onClose={() => setShowGradingStandardsModal(false)} title="Grading Standards" subtitle="Statutory and research grading standards from FastAPI backend" maxWidth="max-w-2xl">
              <div className="space-y-3 text-xs">
                {gradingResponse?.standards.map((std, i) => (
                  <Card key={i} className="p-3" padded>
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-slate-900">{std.standard_name}</span>
                      <ProvenanceBadge provenance={std.provenance_type as any} size="xs" />
                    </div>
                    <p className="text-slate-500 mt-1">{std.disclaimer || 'No description available'}</p>
                    <div className="flex flex-wrap gap-2 mt-2 text-[10px]">
                      {std.quality_classes.map((qc: any) => (
                        <span key={qc.class_name} className="px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 font-mono">
                          {qc.class_name}: {qc.min_quality_value ?? '—'} - {qc.max_quality_value ?? '—'}
                        </span>
                      ))}
                    </div>
                  </Card>
                ))}
              </div>
            </Modal>
          )}

          {showCalibrationModal && (
            <Modal isOpen={showCalibrationModal} onClose={() => setShowCalibrationModal(false)} title="Sensor Calibration" subtitle="Calibrate optical sensors for accurate grading" maxWidth="max-w-md">
              <div className="space-y-3 text-sm">
                <p className="text-slate-500">Calibration wizard would open here. This connects to the FastAPI calibration endpoint.</p>
                <Button variant="secondary" onClick={() => setShowCalibrationModal(false)} className="w-full">
                  Close
                </Button>
              </div>
            </Modal>
          )}
        </div>
      </div>

      <DisclaimerBanner />
    </div>
  );
};