export type ExportMetrics =
  | {
      status: 'ground_truth_missing';
      message: string;
    }
  | {
      status: 'evaluated';
      global: {
        dice: number;
        iou: number;
      };
    };

export type MedicalExportResult = {
  status: 'complete';
  exportId: string;
  objectId: number;
  coverage: {
    cached_frames: number;
    total_frames: number;
  };
  volume: {
    shape_zyx: [number, number, number];
    foreground_voxels: number;
  };
  spatial: {
    status: 'available' | 'voxel_space';
    source: string;
    coordinate_system: string;
    spacing_xyz_mm: [number, number, number];
    warnings: string[];
  };
  mesh: {
    vertices: number;
    faces: number;
    coordinate_system: string;
  };
  metrics: ExportMetrics;
  artifacts: Record<string, string>;
};

export type MedicalExportJob = {
  jobId: string;
  status: 'queued' | 'running' | 'completed' | 'failed';
  stage: string;
  progress: number;
  message?: string;
  result?: MedicalExportResult;
};

type Fetcher = (input: string, init?: RequestInit) => Promise<Response>;

type CreateJobOptions = {
  signal?: AbortSignal;
  fetcher?: Fetcher;
};

type WaitForExportOptions = CreateJobOptions & {
  pollIntervalMs?: number;
  timeoutMs?: number;
  onProgress?: (job: MedicalExportJob) => void;
  now?: () => number;
  sleep?: (milliseconds: number, signal?: AbortSignal) => Promise<void>;
};

function endpointUrl(endpoint: string, path: string): string {
  return `${endpoint.replace(/\/$/, '')}${path}`;
}

function abortError(): Error {
  const error = new Error('导出已取消');
  error.name = 'AbortError';
  return error;
}

function timeoutError(): Error {
  return new Error('3D 重建超时，请检查后端日志后重试');
}

function throwIfAborted(signal?: AbortSignal): void {
  if (signal?.aborted === true) {
    throw abortError();
  }
}

function sleep(milliseconds: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    throwIfAborted(signal);
    const timer = setTimeout(() => {
      signal?.removeEventListener('abort', onAbort);
      resolve();
    }, milliseconds);
    function onAbort() {
      clearTimeout(timer);
      reject(abortError());
    }
    signal?.addEventListener('abort', onAbort, {once: true});
  });
}

export async function createMedicalExportJob(
  endpoint: string,
  sessionId: string,
  objectId: number,
  options: CreateJobOptions = {},
): Promise<MedicalExportJob> {
  throwIfAborted(options.signal);
  const fetcher = options.fetcher ?? fetch;
  const response = await fetcher(
    endpointUrl(endpoint, '/api/segmentations/export'),
    {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({session_id: sessionId, object_id: objectId}),
      signal: options.signal,
    },
  );
  const payload = (await response.json()) as MedicalExportJob & {
    message?: string;
  };
  if (!response.ok) {
    throw new Error(payload.message ?? `导出失败（HTTP ${response.status}）`);
  }
  if (payload.jobId == null) {
    throw new Error('后端未返回导出任务 ID');
  }
  return payload;
}

export async function waitForMedicalExport(
  endpoint: string,
  jobId: string,
  options: WaitForExportOptions = {},
): Promise<MedicalExportResult> {
  const fetcher = options.fetcher ?? fetch;
  const now = options.now ?? Date.now;
  const pause = options.sleep ?? sleep;
  const pollIntervalMs = options.pollIntervalMs ?? 1000;
  const timeoutMs = options.timeoutMs ?? 10 * 60 * 1000;
  const startedAt = now();
  const requestController = new AbortController();
  let timedOut = false;
  const timeout = setTimeout(() => {
    timedOut = true;
    requestController.abort();
  }, timeoutMs);
  const onExternalAbort = () => requestController.abort();
  options.signal?.addEventListener('abort', onExternalAbort, {once: true});

  try {
    for (;;) {
      throwIfAborted(options.signal);
      if (now() - startedAt > timeoutMs) {
        throw timeoutError();
      }
      const response = await fetcher(
        endpointUrl(endpoint, `/api/segmentations/export/${jobId}`),
        {signal: requestController.signal},
      );
      const job = (await response.json()) as MedicalExportJob;
      if (!response.ok) {
        throw new Error(
          job.message ?? `读取导出进度失败（HTTP ${response.status}）`,
        );
      }
      options.onProgress?.(job);
      if (job.status === 'failed') {
        throw new Error(job.message ?? '3D 重建失败');
      }
      if (job.status === 'completed') {
        if (job.result == null) {
          throw new Error('导出任务已完成，但缺少结果数据');
        }
        return job.result;
      }
      await pause(pollIntervalMs, requestController.signal);
    }
  } catch (error) {
    if (timedOut) {
      throw timeoutError();
    }
    if (options.signal?.aborted === true) {
      throw abortError();
    }
    throw error;
  } finally {
    clearTimeout(timeout);
    options.signal?.removeEventListener('abort', onExternalAbort);
  }
}

export async function exportMedicalSegmentation(
  endpoint: string,
  sessionId: string,
  objectId: number,
  options: WaitForExportOptions = {},
): Promise<MedicalExportResult> {
  throwIfAborted(options.signal);
  const timeoutMs = options.timeoutMs ?? 10 * 60 * 1000;
  const now = options.now ?? Date.now;
  const startedAt = now();
  const overallController = new AbortController();
  let timedOut = false;
  const timeout = setTimeout(() => {
    timedOut = true;
    overallController.abort();
  }, timeoutMs);
  const onExternalAbort = () => overallController.abort();
  options.signal?.addEventListener('abort', onExternalAbort, {once: true});

  try {
    const job = await createMedicalExportJob(endpoint, sessionId, objectId, {
      ...options,
      signal: overallController.signal,
    });
    options.onProgress?.(job);
    const remainingMs = Math.max(0, timeoutMs - (now() - startedAt));
    return await waitForMedicalExport(endpoint, job.jobId, {
      ...options,
      signal: overallController.signal,
      timeoutMs: remainingMs,
    });
  } catch (error) {
    if (timedOut) {
      throw timeoutError();
    }
    if (options.signal?.aborted === true) {
      throw abortError();
    }
    throw error;
  } finally {
    clearTimeout(timeout);
    options.signal?.removeEventListener('abort', onExternalAbort);
  }
}

export function artifactUrl(endpoint: string, path: string): string {
  return endpointUrl(endpoint, path);
}
