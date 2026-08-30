export type ModelStatus = {
  id: string;
  label: string;
  filename: string;
  snapshot: number | null;
  role: string;
  architecture: string | null;
  adapterType: string | null;
  loraRank: number | null;
  trainSteps: number | null;
  validationSteps: number | null;
  sha256: string | null;
  available: boolean;
  active: boolean;
  sizeBytes: number | null;
};

export type ProjectStatus = {
  service: {
    status: 'ready';
    device: string;
    modelSize: string;
  };
  activeCheckpoint: string;
  models: ModelStatus[];
  workflow: {
    ctSlices: number | null;
    videoFrames: number | null;
    videoFps: number | null;
    videoCodec: string | null;
    pointCount: number | null;
    pointCloudSlices: number | null;
    threshold: number | null;
  };
  artifacts: {
    manifest: boolean;
    video: boolean;
    pointCloud: boolean;
    mesh: boolean;
  };
  generatedAt: string | null;
};

export async function fetchProjectStatus(
  endpoint: string,
  signal?: AbortSignal,
): Promise<ProjectStatus> {
  const baseUrl = endpoint.replace(/\/$/, '');
  const response = await fetch(`${baseUrl}/api/project-status`, {
    credentials: 'include',
    signal,
  });

  if (!response.ok) {
    throw new Error(`Project status request failed with ${response.status}`);
  }

  return (await response.json()) as ProjectStatus;
}
