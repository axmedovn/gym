'use client';
import { useRef, useCallback, useState } from 'react';
import Webcam from 'react-webcam';
import { Camera, Upload, RotateCcw } from 'lucide-react';
import { useLanguage } from '@/lib/i18n';

interface WebcamCaptureProps {
  onCapture: (file: File) => void;
}

export function WebcamCapture({ onCapture }: WebcamCaptureProps) {
  const { t } = useLanguage();
  const webcamRef = useRef<Webcam>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [mode, setMode] = useState<'upload' | 'camera'>('upload');
  const [preview, setPreview] = useState<string | null>(null);

  const capture = useCallback(() => {
    const imageSrc = webcamRef.current?.getScreenshot();
    if (!imageSrc) return;
    setPreview(imageSrc);
    // Convert base64 to File
    fetch(imageSrc)
      .then((r) => r.blob())
      .then((blob) => {
        const file = new File([blob], 'face.jpg', { type: 'image/jpeg' });
        onCapture(file);
      });
  }, [onCapture]);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const url = URL.createObjectURL(file);
    setPreview(url);
    onCapture(file);
  };

  return (
    <div className="space-y-3">
      <div className="flex gap-2">
        <button
          type="button"
          onClick={() => setMode('camera')}
          className={`flex-1 flex items-center justify-center gap-2 px-3 py-2 rounded-md text-sm font-medium transition-colors ${
            mode === 'camera' ? 'bg-primary text-primary-foreground' : 'bg-secondary text-foreground hover:bg-accent'
          }`}
        >
          <Camera size={16} /> {t('webcam.camera')}
        </button>
        <button
          type="button"
          onClick={() => setMode('upload')}
          className={`flex-1 flex items-center justify-center gap-2 px-3 py-2 rounded-md text-sm font-medium transition-colors ${
            mode === 'upload' ? 'bg-primary text-primary-foreground' : 'bg-secondary text-foreground hover:bg-accent'
          }`}
        >
          <Upload size={16} /> {t('webcam.upload')}
        </button>
      </div>

      {mode === 'camera' && (
        <div className="space-y-2">
          {preview ? (
            <div className="relative">
              <img src={preview} alt={t('reg.previewAlt')} className="w-full rounded-md" />
              <button
                type="button"
                onClick={() => setPreview(null)}
                className="absolute top-2 right-2 p-1 bg-black/60 rounded-full text-white hover:bg-black"
              >
                <RotateCcw size={14} />
              </button>
            </div>
          ) : (
            <>
              <Webcam
                ref={webcamRef}
                audio={false}
                screenshotFormat="image/jpeg"
                className="w-full rounded-md"
                videoConstraints={{ facingMode: 'user' }}
              />
              <button
                type="button"
                onClick={capture}
                className="w-full py-2 bg-primary text-primary-foreground rounded-md text-sm font-medium hover:bg-primary/90"
              >
                {t('webcam.takePhoto')}
              </button>
            </>
          )}
        </div>
      )}

      {mode === 'upload' && (
        <div className="space-y-2">
          {preview && (
            <img src={preview} alt={t('reg.previewAlt')} className="w-full max-h-48 object-cover rounded-md" />
          )}
          <input
            ref={fileInputRef}
            type="file"
            accept="image/*"
            className="hidden"
            onChange={handleFileChange}
          />
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            className="w-full py-2 border-2 border-dashed border-border rounded-md text-muted-foreground text-sm hover:border-primary hover:text-foreground transition-colors"
          >
            {t('webcam.browse')}
          </button>
        </div>
      )}
    </div>
  );
}
