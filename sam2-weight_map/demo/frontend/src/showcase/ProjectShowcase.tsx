import {
  AdjustmentsHorizontalIcon,
  ArrowPathIcon,
  CheckCircleIcon,
  CircleStackIcon,
  ClockIcon,
  CubeTransparentIcon,
  DocumentCheckIcon,
  ExclamationTriangleIcon,
  ServerStackIcon,
  Squares2X2Icon,
  XMarkIcon,
} from '@heroicons/react/24/outline';
import {useCallback, useEffect, useMemo, useState} from 'react';
import {ProjectStatus, fetchProjectStatus} from '@/showcase/projectStatus';
import './ProjectShowcase.scss';

type Props = {
  endpoint: string;
  onOpenSettings: () => void;
  settingsChanged: boolean;
};

function formatNumber(value: number | null | undefined): string {
  return value == null ? '--' : new Intl.NumberFormat('zh-CN').format(value);
}

function formatSize(value: number | null): string {
  if (value == null) {
    return '--';
  }
  return `${(value / 1024 / 1024).toFixed(0)} MB`;
}

function shortHash(value: string | null): string {
  return value == null
    ? '未登记'
    : `${value.slice(0, 10)}...${value.slice(-6)}`;
}

export default function ProjectShowcase({
  endpoint,
  onOpenSettings,
  settingsChanged,
}: Props) {
  const [isOpen, setIsOpen] = useState(false);
  const [status, setStatus] = useState<ProjectStatus | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadStatus = useCallback(
    async (signal?: AbortSignal) => {
      setIsLoading(true);
      setError(null);
      try {
        setStatus(await fetchProjectStatus(endpoint, signal));
      } catch (requestError) {
        if (
          requestError instanceof DOMException &&
          requestError.name === 'AbortError'
        ) {
          return;
        }
        setStatus(null);
        setError('无法读取后端工程状态');
      } finally {
        if (!signal?.aborted) {
          setIsLoading(false);
        }
      }
    },
    [endpoint],
  );

  useEffect(() => {
    const controller = new AbortController();
    loadStatus(controller.signal);
    return () => controller.abort();
  }, [loadStatus]);

  useEffect(() => {
    if (!isOpen) {
      return;
    }
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setIsOpen(false);
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen]);

  const activeModel = useMemo(
    () => status?.models.find(model => model.active),
    [status],
  );

  const workflowStages = [
    {label: 'CT PNG', ready: status?.workflow.ctSlices != null},
    {label: 'H.264 视频', ready: status?.artifacts.video === true},
    {label: 'SAM2 分割', ready: status?.service.status === 'ready'},
    {label: 'PLY 点云', ready: status?.artifacts.pointCloud === true},
  ];

  return (
    <>
      <header className="project-bar">
        <div className="project-brand">
          <span className="project-mark" aria-hidden="true">
            <Squares2X2Icon />
          </span>
          <div className="project-title-group">
            <strong>MedSeg 3D</strong>
            <span>医疗图像分割与重建</span>
          </div>
          <span className="project-stage">研究原型</span>
        </div>

        <div className="project-actions">
          <span
            className={`runtime-status ${status ? 'is-ready' : 'is-offline'}`}
            title={error ?? '后端已连接'}>
            <span aria-hidden="true" />
            {isLoading ? '连接中' : status ? '后端在线' : '后端离线'}
          </span>
          <span className="checkpoint-summary" title={activeModel?.filename}>
            <CircleStackIcon aria-hidden="true" />
            {activeModel?.label ?? 'Checkpoint --'}
          </span>
          <button
            type="button"
            className="evidence-button"
            onClick={() => setIsOpen(true)}>
            <DocumentCheckIcon aria-hidden="true" />
            <span>工程证据</span>
          </button>
          <button
            type="button"
            className={`icon-button ${settingsChanged ? 'has-change' : ''}`}
            onClick={onOpenSettings}
            aria-label="打开连接设置"
            title="连接设置">
            <AdjustmentsHorizontalIcon aria-hidden="true" />
          </button>
        </div>
      </header>

      {isOpen && (
        <button
          type="button"
          className="showcase-backdrop"
          onClick={() => setIsOpen(false)}
          aria-label="关闭工程证据"
        />
      )}

      <aside
        className={`showcase-drawer ${isOpen ? 'is-open' : ''}`}
        aria-hidden={!isOpen}
        aria-label="工程证据面板">
        <div className="drawer-heading">
          <div>
            <span className="section-kicker">INTERVIEW EVIDENCE</span>
            <h2>工程证据</h2>
          </div>
          <button
            type="button"
            className="icon-button"
            onClick={() => setIsOpen(false)}
            aria-label="关闭工程证据"
            title="关闭">
            <XMarkIcon aria-hidden="true" />
          </button>
        </div>

        <div className="drawer-content">
          {error && (
            <div className="status-alert" role="status">
              <ExclamationTriangleIcon aria-hidden="true" />
              <div>
                <strong>{error}</strong>
                <span>{endpoint}</span>
              </div>
              <button type="button" onClick={() => loadStatus()}>
                <ArrowPathIcon aria-hidden="true" />
                重试
              </button>
            </div>
          )}

          <section className="evidence-section">
            <div className="section-title">
              <ServerStackIcon aria-hidden="true" />
              <h3>工作流</h3>
            </div>
            <ol className="pipeline-list">
              {workflowStages.map((stage, index) => (
                <li key={stage.label} className={stage.ready ? 'is-ready' : ''}>
                  <span>
                    {stage.ready ? <CheckCircleIcon /> : <ClockIcon />}
                  </span>
                  <small>0{index + 1}</small>
                  <strong>{stage.label}</strong>
                </li>
              ))}
            </ol>
          </section>

          <section className="evidence-section">
            <div className="section-title">
              <CubeTransparentIcon aria-hidden="true" />
              <h3>复现指标</h3>
            </div>
            <dl className="metric-grid">
              <div>
                <dt>CT 切片</dt>
                <dd>{formatNumber(status?.workflow.ctSlices)}</dd>
              </div>
              <div>
                <dt>视频帧</dt>
                <dd>{formatNumber(status?.workflow.videoFrames)}</dd>
              </div>
              <div>
                <dt>点云点数</dt>
                <dd>{formatNumber(status?.workflow.pointCount)}</dd>
              </div>
              <div>
                <dt>运行设备</dt>
                <dd>{status?.service.device.toUpperCase() ?? '--'}</dd>
              </div>
            </dl>
            <div className="metadata-line">
              <span>{status?.workflow.videoCodec?.toUpperCase() ?? '--'}</span>
              <span>{status?.workflow.videoFps ?? '--'} FPS</span>
              <span>阈值 {status?.workflow.threshold ?? '--'}</span>
            </div>
          </section>

          <section className="evidence-section">
            <div className="section-title">
              <CircleStackIcon aria-hidden="true" />
              <h3>模型权重</h3>
            </div>
            <div className="model-list">
              {(status?.models ?? []).map(model => (
                <div className="model-row" key={model.id}>
                  <div className="model-main">
                    <span
                      className={
                        model.available ? 'model-dot ready' : 'model-dot'
                      }
                    />
                    <div>
                      <strong>{model.label}</strong>
                      <small>{model.filename}</small>
                    </div>
                  </div>
                  <div className="model-meta">
                    {model.active && (
                      <span className="active-label">运行中</span>
                    )}
                    <span>{formatSize(model.sizeBytes)}</span>
                  </div>
                  <div className="model-training">
                    <span>Epoch {model.snapshot ?? '--'}</span>
                    <span>{formatNumber(model.trainSteps)} steps</span>
                    <span>LoRA r={model.loraRank ?? '--'}</span>
                  </div>
                  <code title={model.sha256 ?? undefined}>
                    {shortHash(model.sha256)}
                  </code>
                </div>
              ))}
              {!status && !isLoading && (
                <p className="empty-state">等待后端模型信息</p>
              )}
            </div>
            <p className="section-note">
              权重切换通过启动参数完成，切换后需重启后端。
            </p>
          </section>

          <section className="evidence-section">
            <div className="section-title">
              <DocumentCheckIcon aria-hidden="true" />
              <h3>产物状态</h3>
            </div>
            <ul className="artifact-list">
              <Artifact label="复现清单" ready={status?.artifacts.manifest} />
              <Artifact label="H.264 视频" ready={status?.artifacts.video} />
              <Artifact label="PLY 点云" ready={status?.artifacts.pointCloud} />
              <Artifact label="Mesh 网格" ready={status?.artifacts.mesh} />
            </ul>
          </section>

          <section className="evidence-section boundaries">
            <div className="section-title">
              <ExclamationTriangleIcon aria-hidden="true" />
              <h3>能力边界</h3>
            </div>
            <dl>
              <div>
                <dt>交互式视频分割</dt>
                <dd className="done">已完成</dd>
              </div>
              <div>
                <dt>灰度阈值点云</dt>
                <dd className="done">已完成</dd>
              </div>
              <div>
                <dt>Mask 驱动 Mesh</dt>
                <dd>待完成</dd>
              </div>
              <div>
                <dt>Dice / IoU 验证</dt>
                <dd>无标注数据</dd>
              </div>
              <div>
                <dt>临床诊断用途</dt>
                <dd>不适用</dd>
              </div>
            </dl>
          </section>
        </div>
      </aside>
    </>
  );
}

function Artifact({label, ready}: {label: string; ready?: boolean}) {
  return (
    <li className={ready ? 'is-ready' : ''}>
      {ready ? (
        <CheckCircleIcon aria-hidden="true" />
      ) : (
        <ClockIcon aria-hidden="true" />
      )}
      <span>{label}</span>
      <small>{ready ? '已生成' : '未发现'}</small>
    </li>
  );
}
