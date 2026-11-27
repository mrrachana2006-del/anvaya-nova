/**
 * Quality-analyzer working session.
 *
 * Uploaded photos and the last inference result live here rather than inside the analyzer page,
 * so a farmer can leave the page (for example to check a mandi price) and come back without losing
 * the batch they were working on. The session resets on sign-out and never touches the server.
 */
import React, { createContext, useContext, useEffect, useMemo, useRef, useState } from 'react';
import type { VisionInferenceResponse } from '../services/api';

export interface UploadedFileItem {
  id: string;
  name: string;
  sizeKb: number;
  previewUrl: string;
  file: File;
  uploadedAt: string;
}

interface QualitySessionValue {
  uploadedFiles: UploadedFileItem[];
  setUploadedFiles: React.Dispatch<React.SetStateAction<UploadedFileItem[]>>;
  selectedPreviewImage: string | null;
  setSelectedPreviewImage: React.Dispatch<React.SetStateAction<string | null>>;
  activeFile: File | null;
  setActiveFile: React.Dispatch<React.SetStateAction<File | null>>;
  visionResult: VisionInferenceResponse | null;
  setVisionResult: React.Dispatch<React.SetStateAction<VisionInferenceResponse | null>>;
  inferenceDurationMs: number | null;
  setInferenceDurationMs: React.Dispatch<React.SetStateAction<number | null>>;
  inferenceError: string | null;
  setInferenceError: React.Dispatch<React.SetStateAction<string | null>>;
  selectedSpecimenId: number | null;
  setSelectedSpecimenId: React.Dispatch<React.SetStateAction<number | null>>;
  /** Clears the batch, the preview and every result. */
  reset: () => void;
}

const QualitySessionContext = createContext<QualitySessionValue | undefined>(undefined);

export const QualitySessionProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [uploadedFiles, setUploadedFiles] = useState<UploadedFileItem[]>([]);
  const [selectedPreviewImage, setSelectedPreviewImage] = useState<string | null>(null);
  const [activeFile, setActiveFile] = useState<File | null>(null);
  const [visionResult, setVisionResult] = useState<VisionInferenceResponse | null>(null);
  const [inferenceDurationMs, setInferenceDurationMs] = useState<number | null>(null);
  const [inferenceError, setInferenceError] = useState<string | null>(null);
  const [selectedSpecimenId, setSelectedSpecimenId] = useState<number | null>(null);

  // Signing out (or any unmount of the shell) releases the preview blob URLs held in memory.
  const filesRef = useRef(uploadedFiles);
  filesRef.current = uploadedFiles;
  useEffect(
    () => () => {
      filesRef.current.forEach((item) => URL.revokeObjectURL(item.previewUrl));
    },
    [],
  );

  const reset = () => {
    setUploadedFiles((current) => {
      current.forEach((item) => URL.revokeObjectURL(item.previewUrl));
      return [];
    });
    setSelectedPreviewImage(null);
    setActiveFile(null);
    setVisionResult(null);
    setInferenceDurationMs(null);
    setInferenceError(null);
    setSelectedSpecimenId(null);
  };

  const value = useMemo<QualitySessionValue>(
    () => ({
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
      reset,
    }),
    [
      uploadedFiles,
      selectedPreviewImage,
      activeFile,
      visionResult,
      inferenceDurationMs,
      inferenceError,
      selectedSpecimenId,
    ],
  );

  return (
    <QualitySessionContext.Provider value={value}>{children}</QualitySessionContext.Provider>
  );
};

export function useQualitySession(): QualitySessionValue {
  const context = useContext(QualitySessionContext);
  if (!context) {
    throw new Error('useQualitySession must be used inside a <QualitySessionProvider>.');
  }
  return context;
}
