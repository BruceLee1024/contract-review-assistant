import { ChangeEvent, RefObject, useMemo, useRef, useState } from 'react'
import {
  AlertTriangle,
  Archive,
  BookOpen,
  ChevronLeft,
  ChevronRight,
  CheckCircle2,
  ClipboardList,
  Download,
  FileSearch,
  FileText,
  GanttChartSquare,
  Landmark,
  Library,
  ListChecks,
  Maximize2,
  Minus,
  Plus,
  PlayCircle,
  RefreshCw,
  Scale,
  Search,
  ShieldCheck,
  Trash2,
  UploadCloud,
} from 'lucide-react'
import {
  createReport,
  createTask,
  deleteDocument,
  listDocuments,
  parseDocument,
  previewDocument,
  runPipeline,
  uploadDocument,
  uploadTextContract,
} from './api'
import type { Finding, Report, ReviewDocument, ReviewTask, Severity } from './types'

const sampleContract = `第一条 合同主体：发包人为某城投集团，承包人为某建设公司。
第七条 合同价款与支付：进度款支付70%，发包人应在30日内支付。
第八条 质量保证金：预留合同价款的5%作为质量保证金，缺陷责任期满12个月后返还。
第九条 结算：结算审核期限未明确，最终以审计结果为准。
第十条 变更签证：现场变更须经发包人书面确认后方可计价。
第十一条 违约责任：承包人逾期竣工每日承担违约金，发包人逾期付款责任未明确。`

const sampleFindings: Finding[] = [
  {
    id: 'demo-1',
    rule_id: 'progress-payment-ratio',
    title: '进度款支付比例偏低',
    category: '经营风险',
    risk_type: '回款风险 / 合规关注',
    severity: 'orange',
    contract_excerpt: '进度款支付70%，发包人应在30日内支付。',
    location: '第7条',
    basis: '财建〔2022〕183号（2022-08-01）',
    risk_explanation: '约定比例低于国企工程价款支付重点关注线，可能增加垫资压力。',
    recommendation: '建议争取调整至不低于已完工程价款的80%，并明确逾期付款责任。',
    review_status: 'pending',
  },
  {
    id: 'demo-2',
    rule_id: 'retention-ratio',
    title: '质量保证金比例偏高',
    category: '经营风险',
    risk_type: '资金占用风险',
    severity: 'orange',
    contract_excerpt: '预留合同价款的5%作为质量保证金。',
    location: '第8条',
    basis: '财建〔2022〕183号（2022-08-01）',
    risk_explanation: '质保金比例偏高，会增加合同履约期后的资金沉淀。',
    recommendation: '建议调整至不超过3%，并增加保函替代现金保证金条款。',
    review_status: 'pending',
  },
  {
    id: 'demo-3',
    rule_id: 'subject-consistency',
    title: '合同主体一致性需与招采材料核对',
    category: '合规问题',
    risk_type: '招采一致性',
    severity: 'red',
    contract_excerpt: '',
    location: '未定位',
    basis: '未检索到可引用依据，需人工复核。',
    risk_explanation: '未上传中标通知书、投标文件等外部依据，合同主体一致性需要人工核对。',
    recommendation: '建议上传中标通知书、投标文件、内部审批单并核对签约主体。',
    review_status: 'pending',
  },
  {
    id: 'demo-4',
    rule_id: 'guarantee-cash-replacement',
    title: '保证金可争取保函替代',
    category: '创效机会',
    risk_type: '资金创效',
    severity: 'blue',
    contract_excerpt: '预留合同价款的5%作为质量保证金。',
    location: '第8条',
    basis: '资金创效规则-保函替代现金保证金（v1）',
    risk_explanation: '保证金条款会直接影响现金占用，可优先争取保函替代。',
    recommendation: '建议增加银行保函、保险保函等替代现金保证金方式。',
    review_status: 'pending',
  },
]

const severityLabel: Record<Severity, string> = {
  red: '红色',
  orange: '橙色',
  yellow: '黄色',
  blue: '蓝色',
}

const severityMeaning: Record<Severity, string> = {
  red: '合规问题',
  orange: '经营风险',
  yellow: '优化建议',
  blue: '创效机会',
}

const severityIcon: Record<Severity, JSX.Element> = {
  red: <ShieldCheck size={15} />,
  orange: <AlertTriangle size={15} />,
  yellow: <FileSearch size={15} />,
  blue: <CheckCircle2 size={15} />,
}

const materials = [
  { type: '合同正文', required: true },
  { type: '招标文件', required: false },
  { type: '投标文件', required: false },
  { type: '中标通知书', required: false },
  { type: '合同范本', required: false },
  { type: '企业制度', required: false },
  { type: '商务财务要求', required: false },
]

const procurementTypes = ['招标文件', '投标文件', '中标通知书']

const clauseNavigation = [
  '第一条　合同文件',
  '第三条　工程概况',
  '第三条　承包范围',
  '第四条　合同工期',
  '第五条　质量标准',
  '第六条　验收标准',
  '第七条　合同价款与支付',
  '第八条　变更与签证',
  '第九条　索赔与工期顺延',
  '第十条　违约责任',
  '第十一条　保险',
  '第十二条　争议解决',
]

function App() {
  const [task, setTask] = useState<ReviewTask | null>(null)
  const [contractText, setContractText] = useState(sampleContract)
  const [contractDirty, setContractDirty] = useState(true)
  const [documents, setDocuments] = useState<ReviewDocument[]>([])
  const [findings, setFindings] = useState<Finding[]>(sampleFindings)
  const [report, setReport] = useState<Report | null>(null)
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('本地示例数据已加载，可直接启动后端执行真实流程。')
  const [activeNav, setActiveNav] = useState('审查准备')
  const [activeAux, setActiveAux] = useState('审查报告')
  const prepRef = useRef<HTMLElement>(null)
  const materialRef = useRef<HTMLElement>(null)
  const documentRef = useRef<HTMLElement>(null)
  const findingRef = useRef<HTMLElement>(null)
  const creativeRef = useRef<HTMLElement>(null)
  const supportRef = useRef<HTMLElement>(null)
  const latestDocumentByType = useMemo(() => {
    return documents.reduce<Record<string, ReviewDocument>>((acc, document) => {
      acc[document.document_type] = document
      return acc
    }, {})
  }, [documents])
  const missingProcurement = procurementTypes.filter((type) => !latestDocumentByType[type])
  const parsedDocuments = documents.filter((document) => document.parse_status === 'parsed').length
  const pendingReviewCount = findings.filter((finding) => finding.review_status === 'pending').length
  const counts = useMemo(() => {
    return findings.reduce<Record<Severity, number>>(
      (acc, finding) => {
        acc[finding.severity] += 1
        return acc
      },
      { red: 0, orange: 0, yellow: 0, blue: 0 },
    )
  }, [findings])

  async function ensureTask(): Promise<ReviewTask> {
    if (task) {
      return task
    }
    const created = await createTask()
    setTask(created)
    return created
  }

  async function refreshDocuments(taskId: string) {
    const nextDocuments = await listDocuments(taskId)
    setDocuments(nextDocuments)
    return nextDocuments
  }

  function focusMaterials() {
    setActiveNav('审查准备')
    if (typeof materialRef.current?.scrollIntoView === 'function') {
      materialRef.current.scrollIntoView({ behavior: 'smooth', block: 'center' })
    }
    materialRef.current?.focus()
  }

  function focusRegion(label: string, ref: RefObject<HTMLElement>) {
    setActiveNav(label)
    if (typeof ref.current?.scrollIntoView === 'function') {
      ref.current.scrollIntoView({ behavior: 'smooth', block: 'start' })
    }
    ref.current?.focus()
  }

  function focusAuxiliary(label: string) {
    setActiveAux(label)
    focusRegion(label, supportRef)
  }

  async function handleMaterialUpload(materialType: string, event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) {
      return
    }
    setBusy(true)
    setMessage(`正在上传并解析 ${materialType}...`)
    try {
      const currentTask = await ensureTask()
      const uploaded = await uploadDocument(currentTask.id, materialType, file)
      const parsed = await parseDocument(currentTask.id, uploaded.id)
      const nextDocuments = await refreshDocuments(currentTask.id)
      if (materialType === '合同正文') {
        const preview = await previewDocument(currentTask.id, parsed.id)
        setContractText(preview.preview_text)
        setContractDirty(false)
      }
      const missing = procurementTypes.filter((type) => !nextDocuments.some((document) => document.document_type === type))
      setMessage(missing.length ? `已上传 ${materialType}；缺少 ${missing.join('、')} 时招采一致性仍需人工复核。` : `已上传 ${materialType}，审查依据材料较完整。`)
    } catch (error) {
      setMessage(`上传失败：${error instanceof Error ? error.message : '未知错误'}`)
    } finally {
      setBusy(false)
    }
  }

  async function handleMaterialDelete(document: ReviewDocument) {
    setBusy(true)
    setMessage(`正在删除 ${document.document_type}...`)
    try {
      await deleteDocument(document.task_id, document.id)
      await refreshDocuments(document.task_id)
      if (document.document_type === '合同正文') {
        setContractDirty(true)
      }
      setMessage(`${document.document_type} 已删除，可重新上传。`)
    } catch (error) {
      setMessage(`删除失败：${error instanceof Error ? error.message : '未知错误'}`)
    } finally {
      setBusy(false)
    }
  }

  async function handleMaterialParse(document: ReviewDocument) {
    setBusy(true)
    setMessage(`正在重新解析 ${document.document_type}...`)
    try {
      const parsed = await parseDocument(document.task_id, document.id)
      await refreshDocuments(document.task_id)
      if (document.document_type === '合同正文') {
        const preview = await previewDocument(document.task_id, parsed.id)
        setContractText(preview.preview_text)
        setContractDirty(false)
      }
      setMessage(`${document.document_type} 已解析。`)
    } catch (error) {
      setMessage(`解析失败：${error instanceof Error ? error.message : '未知错误'}`)
    } finally {
      setBusy(false)
    }
  }

  async function handleRunDemo() {
    if (!latestDocumentByType['合同正文'] && !contractText.trim()) {
      setMessage('请先上传合同正文，或在合同原文区域粘贴合同内容后再运行审查。')
      focusMaterials()
      return
    }
    setBusy(true)
    setMessage('正在调用后端审查流水线...')
    try {
      const created = await ensureTask()
      if (!latestDocumentByType['合同正文'] || contractDirty) {
        const uploaded = await uploadTextContract(created.id, contractText)
        const parsed = await parseDocument(created.id, uploaded.id)
        const preview = await previewDocument(created.id, parsed.id)
        setContractText(preview.preview_text)
        setContractDirty(false)
        await refreshDocuments(created.id)
      }
      const nextFindings = await runPipeline(created.id)
      const nextDocuments = await refreshDocuments(created.id)
      const nextReport = await createReport(created.id)
      setFindings(nextFindings)
      setReport(nextReport)
      const missing = procurementTypes.filter((type) => !nextDocuments.some((document) => document.document_type === type))
      setMessage(missing.length ? `真实后端流水线已完成；缺少 ${missing.join('、')}，招采一致性已进入人工复核。` : '真实后端流水线已完成：解析、抽取、规则审查和报告生成已留痕。')
    } catch (error) {
      setMessage(`后端未连接或执行失败，当前展示本地示例：${error instanceof Error ? error.message : '未知错误'}`)
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="app-shell">
      <aside className="sidebar" aria-label="主导航">
        <div className="brand">
          <Landmark size={24} />
          <div>
            <strong>国企合约中台</strong>
            <span>Controlled RAG</span>
          </div>
        </div>
        <nav aria-label="主导航菜单">
          <button className={activeNav === '审查准备' ? 'active' : ''} onClick={() => focusRegion('审查准备', prepRef)}><ClipboardList size={17} />审查准备</button>
          <button className={activeNav === '合同原文' ? 'active' : ''} onClick={() => focusRegion('合同原文', documentRef)}><BookOpen size={17} />合同原文</button>
          <button className={activeNav === '风险清单' ? 'active' : ''} onClick={() => focusRegion('风险清单', findingRef)}><AlertTriangle size={17} />风险清单</button>
          <button className={activeNav === '创效机会' ? 'active' : ''} onClick={() => focusRegion('创效机会', creativeRef)}><GanttChartSquare size={17} />创效机会</button>
          <button className={activeNav === '知识库' ? 'active' : ''} onClick={() => focusAuxiliary('知识库')}><Library size={17} />知识库</button>
          <button className={activeNav === '规则库' ? 'active' : ''} onClick={() => focusAuxiliary('规则库')}><ListChecks size={17} />规则库</button>
          <button className={activeNav === '审查报告' ? 'active' : ''} onClick={() => focusAuxiliary('审查报告')}><Download size={17} />审查报告</button>
        </nav>
        <div className="sidebar-note">
          <Scale size={18} />
          <span>AI 辅助审查，不替代法务、审计或授权审批意见。</span>
        </div>
      </aside>

      <section className="workspace">
        <header className="topbar">
          <div>
            <h1>国企工程合同 AI 审查工作台</h1>
            <p>审查准备、证据定位、规则审查、创效识别和人工复核的一体化流程。</p>
          </div>
          <button className="primary-action" onClick={handleRunDemo} disabled={busy}>
            <PlayCircle size={18} />
            {busy ? '审查中' : '运行审查'}
          </button>
        </header>

        <section className="status-grid" aria-label="审查状态">
          <Metric label="红色合规" value={counts.red} tone="red" detail="合规问题" />
          <Metric label="橙色经营" value={counts.orange} tone="orange" detail="经营风险" />
          <Metric label="黄色优化" value={counts.yellow} tone="yellow" detail="优化建议" />
          <Metric label="蓝色创效" value={counts.blue} tone="blue" detail="创效机会" />
          <Metric label="待复核" value={pendingReviewCount} tone="slate" detail="人工闭环" />
        </section>

        <section className="main-grid">
          <section className="panel task-panel" role="region" aria-label="审查准备" tabIndex={-1} ref={prepRef}>
            <PanelTitle icon={<ClipboardList size={18} />} title="审查准备" />
            <div className="prep-section">
              <h3>项目信息</h3>
              <div className="form-stack">
                <label>项目名称<input value={task?.project_name ?? '城投道路改造项目'} readOnly /></label>
                <label>合同类型<select defaultValue="施工合同"><option>施工合同</option><option>专业分包合同</option><option>材料设备采购合同</option></select></label>
                <label>审查立场<select defaultValue="甲方审查"><option>甲方审查</option><option>乙方审查</option><option>集团管控</option></select></label>
              </div>
            </div>
            <section className="material-region prep-section" aria-label="上传材料" tabIndex={-1} ref={materialRef}>
              <span className="section-kicker">上传材料</span>
              <h3>材料完整性</h3>
              <p className="material-hint">支持 TXT、PDF、DOCX、XLSX。合同正文必传，招采材料缺失时系统会保留人工复核提示。</p>
              <div className="upload-list">
                {materials.map((material) => {
                  const document = latestDocumentByType[material.type]
                  return (
                    <div className="upload-row material-row" data-testid="material-row" key={material.type}>
                      <div className="material-main">
                        <span>{material.type}</span>
                        <small>{material.required ? '必传' : '建议'}</small>
                      </div>
                      <div className="material-file">
                        <strong className={document ? 'ready' : 'missing'}>{document?.filename ?? '待上传'}</strong>
                        <small>{document ? `${document.version} · ${document.content_type || '未知类型'}` : '.txt / .pdf / .docx / .xlsx'}</small>
                      </div>
                      <div className="material-status">
                        <strong className={document?.parse_status === 'failed' ? 'failed' : document?.parse_status === 'parsed' ? 'ready' : 'missing'}>
                          {document ? parseStatusLabel(document.parse_status) : '待上传'}
                        </strong>
                        <small>{document?.error_message || (document ? `${document.chunk_count} 个片段` : '未进入解析')}</small>
                      </div>
                      <div className="material-actions">
                        <label className="icon-action">
                          <UploadCloud size={14} />
                          {document ? '替换' : '上传'}
                          <input accept=".txt,.pdf,.docx,.xlsx" type="file" onChange={(event) => handleMaterialUpload(material.type, event)} />
                        </label>
                        <button className="icon-action" disabled={!document || busy} onClick={() => document && handleMaterialParse(document)}>
                          <RefreshCw size={14} />解析
                        </button>
                        <button className="icon-action danger" disabled={!document || busy} onClick={() => document && handleMaterialDelete(document)}>
                          <Trash2 size={14} />删除
                        </button>
                      </div>
                    </div>
                  )
                })}
              </div>
            </section>
            <section className="prep-section" aria-label="解析状态">
              <h3>解析状态</h3>
              <div className="prep-status">
                <span><CheckCircle2 size={14} />已解析材料 <strong>{parsedDocuments}</strong></span>
                <span><AlertTriangle size={14} />缺少招采依据 <strong>{missingProcurement.length}</strong></span>
              </div>
              <div className="pipeline">
                {['解析', '抽取', '检索', '规则', '报告'].map((step, index) => (
                  <span key={step} className={index < 4 ? 'done' : ''}>{step}</span>
                ))}
              </div>
            </section>
          </section>

          <section className="panel document-panel" tabIndex={-1} ref={documentRef}>
            <ContractReader contractText={contractText} onChange={(nextText) => {
              setContractText(nextText)
              setContractDirty(true)
            }} />
          </section>

          <section className="panel finding-panel" tabIndex={-1} ref={findingRef}>
            <PanelTitle icon={<AlertTriangle size={18} />} title="风险清单" />
            <div className="finding-list">
              {findings.filter((finding) => finding.category !== '创效机会').map((finding) => (
                <FindingCard finding={finding} key={finding.id} />
              ))}
            </div>
          </section>
        </section>

        <section className="lower-grid">
          <section className="panel" tabIndex={-1} ref={creativeRef}>
            <PanelTitle icon={<GanttChartSquare size={18} />} title="创效机会" />
            <div className="finding-list compact">
              {findings.filter((finding) => finding.category === '创效机会').map((finding) => (
                <FindingCard finding={finding} key={finding.id} />
              ))}
            </div>
          </section>
          <section className="panel support-panel" tabIndex={-1} ref={supportRef}>
            <div className="support-tabs" role="tablist" aria-label="辅助审查内容">
              {['知识库', '规则库', '审查报告'].map((tab) => (
                <button
                  aria-selected={activeAux === tab}
                  className={activeAux === tab ? 'active' : ''}
                  key={tab}
                  onClick={() => setActiveAux(tab)}
                  role="tab"
                  type="button"
                >
                  {tab}
                </button>
              ))}
            </div>
            {activeAux === '知识库' && (
              <div className="knowledge-grid" role="tabpanel">
                {['法规政策库', '企业制度库', '合同范本库', '历史审查意见库', '创效规则库'].map((item) => (
                  <span key={item}><Archive size={15} />{item}</span>
                ))}
              </div>
            )}
            {activeAux === '规则库' && (
              <ol className="rule-list" role="tabpanel">
                <li>进度款比例审查</li>
                <li>质保金比例审查</li>
                <li>人工费用周期审查</li>
                <li>结算期限审查</li>
              </ol>
            )}
            {activeAux === '审查报告' && (
              <div className="report-panel" role="tabpanel">
                <div>
                  <PanelTitle icon={<Download size={18} />} title="报告预览" />
                  <p>{message}</p>
                </div>
                <pre>{report?.content ?? '运行真实后端流水线后，这里会生成包含审查摘要、合规问题、经营风险、创效机会和修改建议的报告快照。'}</pre>
              </div>
            )}
          </section>
        </section>
      </section>
    </main>
  )
}

function Metric({ label, value, tone, detail }: { label: string; value: number; tone: Severity | 'slate'; detail: string }) {
  return <div className={`metric ${tone}`}><span>{label}</span><strong>{value}</strong><small>{detail}</small></div>
}

function parseStatusLabel(status: ReviewDocument['parse_status']) {
  if (status === 'parsed') return '已解析'
  if (status === 'failed') return '解析失败'
  return '待解析'
}

function ContractReader({ contractText, onChange }: { contractText: string; onChange: (nextText: string) => void }) {
  const [page, setPage] = useState(23)
  const [zoom, setZoom] = useState(100)
  const [searchTerm, setSearchTerm] = useState('')
  const isDemoContract = contractText.includes('进度款支付70%') || contractText.includes('第七条 合同价款与支付')
  const rawLines = contractText.split(/\n+/).map((line) => line.trim()).filter(Boolean)

  return (
    <div className="contract-reader" role="region" aria-label="合同原文阅读器">
      <div className="reader-title-bar">
        <PanelTitle icon={<FileText size={18} />} title="合同原文" />
      </div>
      <div className="reader-toolbar" aria-label="合同阅读工具栏">
        <div className="reader-control-group page-control">
          <span>页码</span>
          <button type="button" aria-label="上一页" onClick={() => setPage((current) => Math.max(1, current - 1))}><ChevronLeft size={18} /></button>
          <output>{page}</output>
          <span>/ 156</span>
          <button type="button" aria-label="下一页" onClick={() => setPage((current) => Math.min(156, current + 1))}><ChevronRight size={18} /></button>
        </div>
        <span className="toolbar-divider" />
        <div className="reader-control-group zoom-control">
          <button type="button" aria-label="缩小" onClick={() => setZoom((current) => Math.max(80, current - 10))}><Minus size={17} /></button>
          <output>{zoom}%</output>
          <button type="button" aria-label="放大" onClick={() => setZoom((current) => Math.min(140, current + 10))}><Plus size={17} /></button>
        </div>
        <label className="reader-search">
          <Search size={17} />
          <input value={searchTerm} placeholder="搜索条款、关键词" onChange={(event) => setSearchTerm(event.target.value)} />
        </label>
        <div className="reader-tool-actions">
          <button type="button" aria-label="条款列表"><ListChecks size={17} /></button>
          <button type="button" aria-label="全屏查看"><Maximize2 size={17} /></button>
          <button type="button" aria-label="下载原文"><Download size={17} /></button>
        </div>
      </div>
      <div className="reader-content">
        <article className="contract-page" style={{ fontSize: `${15 * (zoom / 100)}px` }}>
          {searchTerm && <div className="search-keyword">当前关键词：{searchTerm}</div>}
          {isDemoContract ? <DemoContractPage /> : <UploadedContractPage lines={rawLines} />}
        </article>
        <aside className="clause-outline">
          <h3>条款导航</h3>
          <nav aria-label="条款导航">
            {clauseNavigation.map((clause) => (
              <button type="button" className={clause.startsWith('第七条') ? 'active' : ''} key={clause}>
                {clause}
              </button>
            ))}
            <span>...</span>
          </nav>
        </aside>
      </div>
      <label className="sr-only" htmlFor="contract-text">合同原文内容</label>
      <textarea
        className="contract-source-editor"
        id="contract-text"
        value={contractText}
        onChange={(event) => onChange(event.target.value)}
      />
    </div>
  )
}

function DemoContractPage() {
  return (
    <>
      <h3>第七条　合同价款与支付</h3>
      <p>7.1 合同价款：本合同工程总价为人民币（大写）肆仟捌佰捌拾万元整（￥48,000,000.00元），含税价，税率为9%。</p>
      <p><mark>7.2 付款方式：</mark></p>
      <p>7.2.1 预付款：合同签订后 20 日内，发包人向承包人支付合同价款的 <mark>10%</mark> 作为预付款。</p>
      <p>7.2.2 <mark>进度款：按月支付，每月支付金额为当月完成工程价款的 70%；</mark>发包人应在收到承包人提交的进度款支付申请并经监理人确认后 <mark className="mark-teal">30 日内</mark> 支付。</p>
      <p>7.2.3 结算款：工程竣工验收合格后 <mark>60 日内</mark>，发包人支付至结算款的 <mark>90%；</mark>剩余 <mark>10%</mark> 作为质量保证金。</p>
      <p>7.2.4 质量保证金：质量保证金在缺陷责任期届满无质量问题 <mark>12 个月内</mark> 为无息返还。</p>
      <p>7.3 计量与确认：</p>
      <p>7.3.1 承包人每月 25 日前监理人提交上月已完成工程量报告及支付申请。</p>
      <p>7.3.2 监理人应在收到报告 7 日内完成核查报送发包人。</p>
      <p>7.4 发票开具：承包人应在收到发包人支付的 5 个工作日内开具合法有效的增值税专用发票。</p>
    </>
  )
}

function UploadedContractPage({ lines }: { lines: string[] }) {
  if (!lines.length) {
    return <p className="empty-reader">暂无可预览的合同原文，请上传或粘贴合同正文。</p>
  }

  return (
    <>
      <h3>合同原文预览</h3>
      {lines.map((line, index) => (
        <p key={`${line}-${index}`}>{line}</p>
      ))}
    </>
  )
}

function PanelTitle({ icon, title }: { icon: JSX.Element; title: string }) {
  return <div className="panel-title">{icon}<h2>{title}</h2></div>
}

function FindingCard({ finding }: { finding: Finding }) {
  return (
    <article className={`finding-card ${finding.severity}`}>
      <div className="finding-head">
        <span className="severity-badge">{severityIcon[finding.severity]}{severityLabel[finding.severity]} · {severityMeaning[finding.severity]}</span>
        <small>{finding.risk_type}</small>
      </div>
      <h3>{finding.title}</h3>
      <p>{finding.risk_explanation}</p>
      <blockquote><strong>依据片段</strong>{finding.contract_excerpt || '未定位到合同原文，需人工复核。'}</blockquote>
      <footer>
        <span>{finding.location}</span>
        <strong><CheckCircle2 size={13} />{finding.review_status === 'pending' ? '待复核' : finding.review_status}</strong>
      </footer>
    </article>
  )
}

export default App
