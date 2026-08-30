import {activeTrackletObjectIdAtom, sessionAtom} from '@/demo/atoms';
import useSettingsContext from '@/settings/useSettingsContext';
import {CheckmarkFilled, Download, WarningAlt} from '@carbon/icons-react';
import {useAtomValue} from 'jotai';
import {useEffect, useRef, useState} from 'react';

import {
  artifactUrl,
  exportMedicalSegmentation,
  MedicalExportJob,
  MedicalExportResult,
} from './medicalExport';

const STAGE_LABELS: Record<string, string> = {
  queued: '等待后台任务',
  preparing_volume: '准备 Mask 体数据',
  writing_volume: '写入 NIfTI 体数据',
  reconstructing_mesh: '执行 Marching Cubes',
  writing_artifacts: '写入 PLY / STL',
  finalizing_manifest: '计算校验和与清单',
  complete: '重建完成',
};

export default function MedicalExportButton() {
  const session = useAtomValue(sessionAtom);
  const activeObjectId = useAtomValue(activeTrackletObjectIdAtom);
  const {settings} = useSettingsContext();
  const [isExporting, setIsExporting] = useState(false);
  const [job, setJob] = useState<MedicalExportJob | null>(null);
  const [result, setResult] = useState<MedicalExportResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const dialogRef = useRef<HTMLDialogElement>(null);
  const abortControllerRef = useRef<AbortController | null>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (
      (isExporting || result != null || error != null) &&
      dialog != null &&
      !dialog.open
    ) {
      dialog.showModal();
    }
  }, [error, isExporting, result]);

  useEffect(
    () => () => {
      abortControllerRef.current?.abort();
    },
    [],
  );

  async function handleExport() {
    if (session == null || activeObjectId == null) {
      return;
    }
    abortControllerRef.current?.abort();
    const controller = new AbortController();
    abortControllerRef.current = controller;
    setIsExporting(true);
    setJob({
      jobId: '',
      status: 'queued',
      stage: 'queued',
      progress: 0,
      message: '正在提交导出任务',
    });
    setResult(null);
    setError(null);
    try {
      setResult(
        await exportMedicalSegmentation(
          settings.inferenceAPIEndpoint,
          session.id,
          activeObjectId,
          {
            signal: controller.signal,
            onProgress: setJob,
          },
        ),
      );
    } catch (exportError) {
      if (
        controller === abortControllerRef.current &&
        !(exportError instanceof Error && exportError.name === 'AbortError')
      ) {
        setError(
          exportError instanceof Error ? exportError.message : '导出失败',
        );
      }
    } finally {
      if (controller === abortControllerRef.current) {
        setIsExporting(false);
        abortControllerRef.current = null;
      }
    }
  }

  function closeDialog() {
    dialogRef.current?.close();
    setJob(null);
    setResult(null);
    setError(null);
  }

  const metrics = result?.metrics;

  return (
    <>
      <button
        type="button"
        className="btn btn-outline rounded-md"
        disabled={isExporting || session == null || activeObjectId == null}
        onClick={handleExport}>
        <Download size={20} aria-hidden="true" />
        {isExporting ? `重建 ${job?.progress ?? 0}%` : '导出 3D'}
      </button>

      {(isExporting || result != null || error != null) && (
        <dialog
          ref={dialogRef}
          className="w-[min(92vw,640px)] max-w-[640px] border-0 bg-transparent p-0 text-black backdrop:bg-black/70"
          onCancel={event => {
            if (isExporting) {
              event.preventDefault();
            }
          }}
          onClose={closeDialog}>
          <div className="w-full rounded-lg bg-white p-6 text-black shadow-xl">
            <div className="flex items-center gap-3">
              {isExporting ? (
                <Download size={24} className="text-blue-600" />
              ) : error == null ? (
                <CheckmarkFilled size={24} className="text-emerald-600" />
              ) : (
                <WarningAlt size={24} className="text-red-600" />
              )}
              <h3 className="text-lg font-semibold">
                {isExporting
                  ? '3D 重建进行中'
                  : error == null
                    ? '3D 重建完成'
                    : '导出失败'}
              </h3>
            </div>

            {isExporting && (
              <div className="mt-5" aria-live="polite">
                <div className="mb-2 flex items-center justify-between text-sm">
                  <span>
                    {STAGE_LABELS[job?.stage ?? 'queued'] ?? job?.message}
                  </span>
                  <span className="font-mono">{job?.progress ?? 0}%</span>
                </div>
                <div
                  className="h-2 w-full overflow-hidden rounded bg-gray-200"
                  role="progressbar"
                  aria-valuemin={0}
                  aria-valuemax={100}
                  aria-valuenow={job?.progress ?? 0}>
                  <div
                    className="h-full bg-blue-600 transition-[width] duration-300"
                    style={{width: `${job?.progress ?? 0}%`}}
                  />
                </div>
                <p className="mt-3 text-sm text-gray-500">
                  导出在本机后台执行，完成后可下载体数据、Mesh 与校验清单。
                </p>
              </div>
            )}

            {error != null && <p className="mt-4 text-sm">{error}</p>}

            {result != null && (
              <div className="mt-5 space-y-4 text-sm">
                <dl className="grid grid-cols-2 gap-x-6 gap-y-3">
                  <dt className="text-gray-500">Mask 覆盖</dt>
                  <dd className="text-right font-mono">
                    {result.coverage.cached_frames}/
                    {result.coverage.total_frames} 帧
                  </dd>
                  <dt className="text-gray-500">前景体素</dt>
                  <dd className="text-right font-mono">
                    {result.volume.foreground_voxels.toLocaleString()}
                  </dd>
                  <dt className="text-gray-500">Mesh</dt>
                  <dd className="text-right font-mono">
                    {result.mesh.vertices.toLocaleString()} 点 /{' '}
                    {result.mesh.faces.toLocaleString()} 面
                  </dd>
                  <dt className="text-gray-500">DICOM 空间</dt>
                  <dd className="text-right">
                    {result.spatial.status === 'available'
                      ? '已绑定 LPS'
                      : '未绑定，使用体素坐标'}
                  </dd>
                  <dt className="text-gray-500">Dice / IoU</dt>
                  <dd className="text-right font-mono">
                    {metrics?.status === 'evaluated'
                      ? `${metrics.global.dice.toFixed(4)} / ${metrics.global.iou.toFixed(4)}`
                      : '等待真实标注'}
                  </dd>
                </dl>

                <div className="flex flex-wrap gap-2 border-t border-gray-200 pt-4">
                  {[
                    'mask_volume.nii.gz',
                    'mesh.ply',
                    'mesh.stl',
                    'manifest.json',
                  ].map(name => (
                    <a
                      key={name}
                      className="btn btn-sm rounded-md"
                      href={artifactUrl(
                        settings.inferenceAPIEndpoint,
                        result.artifacts[name],
                      )}>
                      <Download size={16} aria-hidden="true" />
                      {name}
                    </a>
                  ))}
                </div>
              </div>
            )}

            {!isExporting && (
              <div className="mt-5 flex justify-end">
                <button
                  type="button"
                  className="btn rounded-md"
                  onClick={closeDialog}>
                  关闭
                </button>
              </div>
            )}
          </div>
        </dialog>
      )}
    </>
  );
}
