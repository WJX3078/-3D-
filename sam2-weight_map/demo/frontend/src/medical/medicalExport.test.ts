import assert from 'node:assert/strict';
import test from 'node:test';

import {
  createMedicalExportJob,
  exportMedicalSegmentation,
  waitForMedicalExport,
} from './medicalExport';

function jsonResponse(payload: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => payload,
  } as Response;
}

test('creates an export job and sends the selected session and object', async () => {
  let requestBody = '';
  const fetcher = async (_input: string, init?: RequestInit) => {
    requestBody = String(init?.body);
    return jsonResponse({jobId: 'job-1', status: 'queued'}, 202);
  };

  const job = await createMedicalExportJob(
    'http://localhost:7263/',
    'session-1',
    4,
    {fetcher},
  );

  assert.equal(job.jobId, 'job-1');
  assert.deepEqual(JSON.parse(requestBody), {
    session_id: 'session-1',
    object_id: 4,
  });
});

test('polls until completion and reports progress', async () => {
  const payloads = [
    {jobId: 'job-1', status: 'queued', stage: 'queued', progress: 0},
    {
      jobId: 'job-1',
      status: 'running',
      stage: 'reconstructing_mesh',
      progress: 50,
    },
    {
      jobId: 'job-1',
      status: 'completed',
      stage: 'complete',
      progress: 100,
      result: {status: 'complete', exportId: 'export-1'},
    },
  ];
  const updates: number[] = [];
  const fetcher = async () => jsonResponse(payloads.shift());

  const result = await waitForMedicalExport('http://localhost:7263', 'job-1', {
    fetcher,
    pollIntervalMs: 0,
    sleep: async () => undefined,
    onProgress: job => updates.push(job.progress),
  });

  assert.equal(result.exportId, 'export-1');
  assert.deepEqual(updates, [0, 50, 100]);
});

test('surfaces a failed background job', async () => {
  const fetcher = async () =>
    jsonResponse({
      jobId: 'job-2',
      status: 'failed',
      stage: 'failed',
      progress: 25,
      message: 'mesh reconstruction failed',
    });

  await assert.rejects(
    waitForMedicalExport('http://localhost:7263', 'job-2', {fetcher}),
    /mesh reconstruction failed/,
  );
});

test('times out when a job never reaches a terminal state', async () => {
  let clock = 0;
  const fetcher = async () => {
    clock += 20;
    return jsonResponse({
      jobId: 'job-3',
      status: 'running',
      stage: 'writing_volume',
      progress: 25,
    });
  };

  await assert.rejects(
    waitForMedicalExport('http://localhost:7263', 'job-3', {
      fetcher,
      timeoutMs: 10,
      now: () => clock,
      sleep: async () => undefined,
    }),
    /超时/,
  );
});

test('aborts an in-flight progress request when the timeout expires', async () => {
  const fetcher = async (
    _input: string,
    init?: RequestInit,
  ): Promise<Response> =>
    new Promise((_resolve, reject) => {
      init?.signal?.addEventListener(
        'abort',
        () => {
          const error = new Error('request aborted');
          error.name = 'AbortError';
          reject(error);
        },
        {once: true},
      );
    });

  await assert.rejects(
    waitForMedicalExport('http://localhost:7263', 'job-timeout', {
      fetcher,
      timeoutMs: 10,
    }),
    /超时/,
  );
});

test('applies the overall timeout to the job creation request', async () => {
  const fetcher = async (
    _input: string,
    init?: RequestInit,
  ): Promise<Response> =>
    new Promise((_resolve, reject) => {
      init?.signal?.addEventListener(
        'abort',
        () => {
          const error = new Error('request aborted');
          error.name = 'AbortError';
          reject(error);
        },
        {once: true},
      );
    });

  await assert.rejects(
    exportMedicalSegmentation('http://localhost:7263', 'session', 1, {
      fetcher,
      timeoutMs: 10,
    }),
    /超时/,
  );
});

test('honors an aborted export without polling', async () => {
  const controller = new AbortController();
  controller.abort();
  let requests = 0;

  await assert.rejects(
    waitForMedicalExport('http://localhost:7263', 'job-4', {
      signal: controller.signal,
      fetcher: async () => {
        requests += 1;
        return jsonResponse({});
      },
    }),
    error => error instanceof Error && error.name === 'AbortError',
  );
  assert.equal(requests, 0);
});
