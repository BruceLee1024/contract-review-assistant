import { ChangeEvent, useEffect, useMemo, useRef, useState } from 'react'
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
  Settings2,
  ShieldCheck,
  Trash2,
  UploadCloud,
} from 'lucide-react'
import {
  createReport,
  createTask,
  deleteDocument,
  listAdminReviewRules,
  listFindings,
  listDocuments,
  listKnowledgeSources,
  listReports,
  listReviewRules,
  listTasks,
  parseDocument,
  previewDocument,
  reviewFinding,
  runPipeline,
  updateAdminReviewRule,
  uploadDocument,
  uploadTextContract,
} from './api'
import type { Finding, KnowledgeSource, Report, ReviewDocument, ReviewRule, ReviewTask, ReviewTaskCreate, Severity } from './types'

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

const defaultTaskForm: ReviewTaskCreate = {
  project_name: '城投道路改造项目',
  contract_type: '施工合同',
  review_stance: '甲方审查',
  created_by: '合约部',
}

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
  const [taskForm, setTaskForm] = useState<ReviewTaskCreate>(defaultTaskForm)
  const [tasks, setTasks] = useState<ReviewTask[]>([])
  const [contractText, setContractText] = useState(sampleContract)
  const [contractDirty, setContractDirty] = useState(true)
  const [documents, setDocuments] = useState<ReviewDocument[]>([])
  const [findings, setFindings] = useState<Finding[]>(sampleFindings)
  const [report, setReport] = useState<Report | null>(null)
  const [knowledgeSources, setKnowledgeSources] = useState<KnowledgeSource[]>([])
  const [reviewRules, setReviewRules] = useState<ReviewRule[]>([])
  const [adminReviewRules, setAdminReviewRules] = useState<ReviewRule[]>([])
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('本地示例数据已加载，可直接启动后端执行真实流程。')
  const [activeNav, setActiveNav] = useState('审查准备')
  const [uploadMaterialType, setUploadMaterialType] = useState(materials[0].type)
  const activePageRef = useRef<HTMLElement>(null)
  const materialRef = useRef<HTMLElement>(null)
  const latestDocumentByType = useMemo(() => {
    return documents.reduce<Record<string, ReviewDocument>>((acc, document) => {
      acc[document.document_type] = document
      return acc
    }, {})
  }, [documents])
  const missingProcurement = procurementTypes.filter((type) => !latestDocumentByType[type])
  const parsedDocuments = documents.filter((document) => document.parse_status === 'parsed').length
  const pendingReviewCount = findings.filter((finding) => finding.review_status === 'pending').length
  const riskFindings = findings.filter((finding) => finding.category !== '创效机会')
  const creativeFindings = findings.filter((finding) => finding.category === '创效机会')
  const counts = useMemo(() => {
    return findings.reduce<Record<Severity, number>>(
      (acc, finding) => {
        acc[finding.severity] += 1
        return acc
      },
      { red: 0, orange: 0, yellow: 0, blue: 0 },
    )
  }, [findings])

  useEffect(() => {
    activePageRef.current?.focus()
  }, [activeNav])

  useEffect(() => {
    async function loadInitialData() {
      try {
        const [nextTasks, nextKnowledgeSources, nextReviewRules] = await Promise.all([
          listTasks(),
          listKnowledgeSources(),
          listReviewRules(),
        ])
        setTasks(nextTasks)
        setKnowledgeSources(nextKnowledgeSources)
        setReviewRules(nextReviewRules)
        if (nextTasks.length) {
          await selectTask(nextTasks[0])
        }
      } catch (error) {
        setMessage(`后端未连接，当前展示本地示例：${error instanceof Error ? error.message : '未知错误'}`)
      }
    }
    loadInitialData()
  }, [])

  async function ensureTask(): Promise<ReviewTask> {
    if (task) {
      return task
    }
    const created = await createTask(taskForm)
    setTask(created)
    setTasks((current) => [created, ...current.filter((item) => item.id !== created.id)])
    return created
  }

  async function handleCreateTask() {
    setBusy(true)
    setMessage('正在创建审查任务...')
    try {
      const created = await createTask(taskForm)
      setTask(created)
      setTasks((current) => [created, ...current.filter((item) => item.id !== created.id)])
      setDocuments([])
      setFindings([])
      setReport(null)
      setContractDirty(true)
      setMessage(`已创建任务：${created.project_name}`)
    } catch (error) {
      setMessage(`创建任务失败：${error instanceof Error ? error.message : '未知错误'}`)
    } finally {
      setBusy(false)
    }
  }

  async function selectTask(nextTask: ReviewTask) {
    setTask(nextTask)
    setTaskForm({
      project_name: nextTask.project_name,
      contract_type: nextTask.contract_type,
      review_stance: nextTask.review_stance,
      created_by: nextTask.created_by,
    })
    try {
      const [nextDocuments, nextFindings, nextReports] = await Promise.all([
        listDocuments(nextTask.id),
        listFindings(nextTask.id),
        listReports(nextTask.id),
      ])
      setDocuments(nextDocuments)
      setFindings(nextFindings.length ? nextFindings : sampleFindings)
      setReport(nextReports.at(-1) ?? null)
      const contractDocument = nextDocuments.find((document) => document.document_type === '合同正文')
      if (contractDocument) {
        const preview = await previewDocument(nextTask.id, contractDocument.id)
        setContractText(preview.preview_text)
        setContractDirty(false)
      }
      setMessage(`已加载任务：${nextTask.project_name}`)
    } catch (error) {
      setMessage(`加载任务失败：${error instanceof Error ? error.message : '未知错误'}`)
    }
  }

  async function refreshDocuments(taskId: string) {
    const nextDocuments = await listDocuments(taskId)
    setDocuments(nextDocuments)
    return nextDocuments
  }

  function focusMaterials() {
    setActiveNav('审查准备')
    window.setTimeout(() => {
      if (typeof materialRef.current?.scrollIntoView === 'function') {
        materialRef.current.scrollIntoView({ behavior: 'smooth', block: 'center' })
      }
      materialRef.current?.focus()
    }, 0)
  }

  async function openPage(label: string) {
    setActiveNav(label)
    if (label === '规则配置') {
      await loadAdminReviewRules()
    }
  }

  async function loadAdminReviewRules() {
    try {
      const nextRules = await listAdminReviewRules()
      setAdminReviewRules(nextRules)
    } catch (error) {
      setMessage(`规则配置后台加载失败：${error instanceof Error ? error.message : '未知错误'}`)
    }
  }

  async function handleToggleAdminRule(rule: ReviewRule) {
    setBusy(true)
    try {
      const updated = await updateAdminReviewRule(rule.id, { enabled: !rule.enabled })
      setAdminReviewRules((current) => current.map((item) => (item.id === updated.id ? updated : item)))
      setReviewRules(await listReviewRules())
      setMessage(`规则已${updated.enabled ? '启用' : '停用'}：${updated.name}`)
    } catch (error) {
      setMessage(`规则状态更新失败：${error instanceof Error ? error.message : '未知错误'}`)
    } finally {
      setBusy(false)
    }
  }

  function inferMaterialType(filename: string) {
    const normalized = filename.toLowerCase()
    const aliases: Array<[string, string[]]> = [
      ['中标通知书', ['中标通知书', '中标']],
      ['招标文件', ['招标文件', '招标']],
      ['投标文件', ['投标文件', '投标']],
      ['合同范本', ['合同范本', '范本', '示范文本']],
      ['企业制度', ['企业制度', '制度', '办法']],
      ['商务财务要求', ['商务财务要求', '商务', '财务']],
      ['合同正文', ['合同正文', '合同', '协议']],
    ]
    return aliases.find(([, keywords]) => keywords.some((keyword) => normalized.includes(keyword)))?.[0] ?? uploadMaterialType
  }

  async function uploadMaterialFile(taskId: string, materialType: string, file: File) {
    const uploaded = await uploadDocument(taskId, materialType, file)
    const parsed = await parseDocument(taskId, uploaded.id)
    if (materialType === '合同正文') {
      const preview = await previewDocument(taskId, parsed.id)
      setContractText(preview.preview_text)
      setContractDirty(false)
    }
  }

  async function handleMaterialBatchUpload(event: ChangeEvent<HTMLInputElement>) {
    const files = Array.from(event.target.files ?? [])
    event.target.value = ''
    if (!files.length) {
      return
    }
    setBusy(true)
    setMessage(`正在上传并解析 ${files.length} 份材料...`)
    try {
      const currentTask = await ensureTask()
      for (const file of files) {
        const materialType = files.length === 1 ? uploadMaterialType : inferMaterialType(file.name)
        await uploadMaterialFile(currentTask.id, materialType, file)
      }
      const nextDocuments = await refreshDocuments(currentTask.id)
      const missing = procurementTypes.filter((type) => !nextDocuments.some((document) => document.document_type === type))
      setMessage(missing.length ? `已上传 ${files.length} 份材料；缺少 ${missing.join('、')} 时招采一致性仍需人工复核。` : `已上传 ${files.length} 份材料，审查依据材料较完整。`)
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
      setTasks((current) => current.map((item) => (item.id === created.id ? { ...item, status: 'reviewed' } : item)))
      const missing = procurementTypes.filter((type) => !nextDocuments.some((document) => document.document_type === type))
      setMessage(missing.length ? `真实后端流水线已完成；缺少 ${missing.join('、')}，招采一致性已进入人工复核。` : '真实后端流水线已完成：解析、抽取、规则审查和报告生成已留痕。')
    } catch (error) {
      setMessage(`后端未连接或执行失败，当前展示本地示例：${error instanceof Error ? error.message : '未知错误'}`)
    } finally {
      setBusy(false)
    }
  }

  async function handleReviewFinding(findingId: string, reviewStatus: string, reviewerComment: string) {
    setBusy(true)
    setMessage('正在保存复核意见...')
    try {
      const updated = await reviewFinding(findingId, reviewStatus, reviewerComment)
      setFindings((current) => current.map((finding) => (finding.id === updated.id ? updated : finding)))
      setMessage(`已保存复核意见：${updated.title}`)
    } catch (error) {
      setMessage(`保存复核失败：${error instanceof Error ? error.message : '未知错误'}`)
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
          <button className={activeNav === '审查准备' ? 'active' : ''} onClick={() => { void openPage('审查准备') }}><ClipboardList size={17} />审查准备</button>
          <button className={activeNav === '合同原文' ? 'active' : ''} onClick={() => { void openPage('合同原文') }}><BookOpen size={17} />合同原文</button>
          <button className={activeNav === '风险清单' ? 'active' : ''} onClick={() => { void openPage('风险清单') }}><AlertTriangle size={17} />风险清单</button>
          <button className={activeNav === '创效机会' ? 'active' : ''} onClick={() => { void openPage('创效机会') }}><GanttChartSquare size={17} />创效机会</button>
          <button className={activeNav === '知识库' ? 'active' : ''} onClick={() => { void openPage('知识库') }}><Library size={17} />知识库</button>
          <button className={activeNav === '规则库' ? 'active' : ''} onClick={() => { void openPage('规则库') }}><ListChecks size={17} />规则库</button>
          <button className={activeNav === '规则配置' ? 'active' : ''} onClick={() => { void openPage('规则配置') }}><Settings2 size={17} />规则配置</button>
          <button className={activeNav === '审查报告' ? 'active' : ''} onClick={() => { void openPage('审查报告') }}><Download size={17} />审查报告</button>
        </nav>
        <div className="sidebar-note">
          <Scale size={18} />
          <span>AI 辅助审查，不替代法务、审计或授权审批意见。</span>
        </div>
      </aside>

      <section className={`workspace ${activeNav === '审查准备' ? 'prep-workspace' : ''}`}>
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

        {activeNav !== '审查准备' && (
          <section className="status-grid" aria-label="审查状态">
            <Metric label="红色合规" value={counts.red} tone="red" detail="合规问题" />
            <Metric label="橙色经营" value={counts.orange} tone="orange" detail="经营风险" />
            <Metric label="黄色优化" value={counts.yellow} tone="yellow" detail="优化建议" />
            <Metric label="蓝色创效" value={counts.blue} tone="blue" detail="创效机会" />
            <Metric label="待复核" value={pendingReviewCount} tone="slate" detail="人工闭环" />
          </section>
        )}

        {activeNav !== '审查准备' && <p className="workflow-message" role="status">{message}</p>}

        <section className="page-shell">
          {activeNav === '审查准备' && (
            <section className="page-panel prep-page" role="region" aria-label="审查准备" tabIndex={-1} ref={activePageRef}>
              <div className="prep-layout">
                <aside className="prep-left-column" aria-label="审查准备概览">
                  <div className="workflow-message prep-message" role="status">{message}</div>
                  <section className="prep-progress-card" aria-label="审查进度">
                    <PanelTitle icon={<FileSearch size={18} />} title="审查进度" />
                    <ol className="progress-steps">
                      <li className="done">
                        <span><CheckCircle2 size={14} /></span>
                        <div>
                          <strong>文件解析完成</strong>
                          <small>{parsedDocuments} 份文件已提取内容</small>
                        </div>
                      </li>
                      <li className="active">
                        <span><RefreshCw size={14} /></span>
                        <div>
                          <strong>AI 规则审查中</strong>
                          <small>{reviewRules.length || sampleFindings.length} 条规则可参与比对</small>
                        </div>
                      </li>
                      <li>
                        <span />
                        <div>
                          <strong>风险报告生成</strong>
                          <small>{report ? '报告快照已生成' : '等待审查完成'}</small>
                        </div>
                      </li>
                    </ol>
                  </section>
                  <section className="prep-metric-grid" aria-label="审查状态">
                    <Metric label="红色合规" value={counts.red} tone="red" detail="合规问题" />
                    <Metric label="橙色经营" value={counts.orange} tone="orange" detail="经营风险" />
                    <Metric label="黄色优化" value={counts.yellow} tone="yellow" detail="优化建议" />
                    <Metric label="蓝色创效" value={counts.blue} tone="blue" detail="创效机会" />
                    <Metric label="待人工复核" value={pendingReviewCount} tone="slate" detail="项待办" />
                  </section>
                </aside>

                <section className="prep-config-card" aria-label="审查任务配置">
                  <div className="prep-config-head">
                    <PanelTitle icon={<ClipboardList size={18} />} title="审查任务配置" />
                  </div>
                  <div className="prep-flow" data-layout="horizontal-sections" data-testid="prep-flow">
                    <div className="prep-section project-info-section">
                      <span className="section-kicker">项目基础信息</span>
                      <h3>项目信息</h3>
                      <div className="form-stack project-info-fields" data-layout="horizontal" data-testid="project-info-fields">
                        <label>已有任务
                          <select
                            value={task?.id ?? ''}
                            onChange={(event) => {
                              const selected = tasks.find((item) => item.id === event.target.value)
                              if (selected) {
                                selectTask(selected)
                              }
                            }}
                          >
                            <option value="">新建任务</option>
                            {tasks.map((item) => (
                              <option value={item.id} key={item.id}>{item.project_name} · {item.status}</option>
                            ))}
                          </select>
                        </label>
                        <label className="project-name-field">项目名称<input value={taskForm.project_name} onChange={(event) => setTaskForm((current) => ({ ...current, project_name: event.target.value }))} /></label>
                        <label>创建人<input value={taskForm.created_by} onChange={(event) => setTaskForm((current) => ({ ...current, created_by: event.target.value }))} /></label>
                        <label>合同类型
                          <select value={taskForm.contract_type} onChange={(event) => setTaskForm((current) => ({ ...current, contract_type: event.target.value }))}>
                            <option>施工合同</option><option>专业分包合同</option><option>材料设备采购合同</option>
                          </select>
                        </label>
                        <label>审查立场
                          <select value={taskForm.review_stance} onChange={(event) => setTaskForm((current) => ({ ...current, review_stance: event.target.value }))}>
                            <option>甲方审查</option><option>乙方审查</option><option>集团管控</option>
                          </select>
                        </label>
                        <button className="secondary-action" type="button" disabled={busy} onClick={handleCreateTask}>创建任务</button>
                      </div>
                    </div>
                    <section className="material-region prep-section" aria-label="上传材料" tabIndex={-1} ref={materialRef}>
                      <div className="material-section-head">
                        <div>
                          <span className="section-kicker">上传材料</span>
                          <h3>材料完整性</h3>
                          <p className="material-hint">支持 TXT、PDF、DOCX、XLSX。合同正文必传，招采材料缺失时系统会保留人工复核提示。</p>
                        </div>
                        <label className="bulk-upload-button">
                          <UploadCloud size={16} />
                          批量上传
                          <input aria-label="批量上传材料" accept=".txt,.pdf,.docx,.xlsx" multiple type="file" onChange={handleMaterialBatchUpload} disabled={busy} />
                        </label>
                      </div>
                      <label className="material-type-select">上传材料类型
                        <select value={uploadMaterialType} onChange={(event) => setUploadMaterialType(event.target.value)}>
                          {materials.map((material) => (
                            <option key={material.type}>{material.type}</option>
                          ))}
                        </select>
                      </label>
                      <div className="material-table-wrap">
                        <table className="material-table" aria-label="材料完整性清单">
                      <thead>
                        <tr>
                          <th>材料</th>
                          <th>文件</th>
                          <th>解析状态</th>
                          <th>操作</th>
                        </tr>
                      </thead>
                      <tbody>
                        {materials.map((material) => {
                          const document = latestDocumentByType[material.type]
                          return (
                            <tr data-testid="material-row" key={material.type}>
                              <td>
                                <strong>{material.type}</strong>
                                <small>{material.required ? '必传' : '建议'}</small>
                              </td>
                              <td>
                                <strong className={document ? 'ready' : 'missing'}>{document?.filename ?? '待上传'}</strong>
                                <small>{document ? `${document.version} · ${document.content_type || '未知类型'}` : '.txt / .pdf / .docx / .xlsx'}</small>
                              </td>
                              <td>
                                <strong className={document?.parse_status === 'failed' ? 'failed' : document?.parse_status === 'parsed' ? 'ready' : 'missing'}>
                                  {document ? parseStatusLabel(document.parse_status) : '待上传'}
                                </strong>
                                <small>{document?.error_message || (document ? `${document.chunk_count} 个片段` : '未进入解析')}</small>
                              </td>
                              <td>
                                <div className="material-actions">
                                  <button className="icon-action" disabled={!document || busy} onClick={() => document && handleMaterialParse(document)}>
                                    <RefreshCw size={14} />解析
                                  </button>
                                  <button className="icon-action danger" disabled={!document || busy} onClick={() => document && handleMaterialDelete(document)}>
                                    <Trash2 size={14} />删除
                                  </button>
                                </div>
                              </td>
                            </tr>
                          )
                        })}
                      </tbody>
                        </table>
                      </div>
                    </section>
                    <section className="prep-section parse-status-section" aria-label="解析状态">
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
                  </div>
                </section>
              </div>
            </section>
          )}

          {activeNav === '合同原文' && (
            <section className="panel page-panel document-panel" aria-label="合同原文页面" tabIndex={-1} ref={activePageRef}>
              <ContractReader contractText={contractText} onChange={(nextText) => {
                setContractText(nextText)
                setContractDirty(true)
              }} />
            </section>
          )}

          {activeNav === '风险清单' && (
            <section className="panel page-panel finding-panel" aria-label="风险清单页面" tabIndex={-1} ref={activePageRef}>
              <PanelTitle icon={<AlertTriangle size={18} />} title="风险清单" />
              <div className="finding-list page-list">
                {riskFindings.map((finding) => (
                  <FindingCard finding={finding} key={finding.id} onReview={handleReviewFinding} />
                ))}
              </div>
            </section>
          )}

          {activeNav === '创效机会' && (
            <section className="panel page-panel" aria-label="创效机会页面" tabIndex={-1} ref={activePageRef}>
              <PanelTitle icon={<GanttChartSquare size={18} />} title="创效机会" />
              <div className="finding-list page-list">
                {creativeFindings.map((finding) => (
                  <FindingCard finding={finding} key={finding.id} onReview={handleReviewFinding} />
                ))}
              </div>
            </section>
          )}

          {activeNav === '知识库' && (
            <section className="panel page-panel" aria-label="知识库页面" tabIndex={-1} ref={activePageRef}>
              <PanelTitle icon={<Library size={18} />} title="知识库" />
              <div className="knowledge-grid knowledge-list">
                {knowledgeSources.map((source) => (
                  <article key={source.id}>
                    <strong><Archive size={15} />{source.title}</strong>
                    <small>{source.category} · {source.version} · {source.effective ? '生效' : '停用'}</small>
                    <p>{source.text}</p>
                    <em>{source.contract_types.join('、') || '全部合同类型'}</em>
                  </article>
                ))}
                {!knowledgeSources.length && <p className="empty-state">后端连接后显示真实知识源。</p>}
              </div>
            </section>
          )}

          {activeNav === '规则库' && (
            <section className="panel page-panel" aria-label="规则库页面" tabIndex={-1} ref={activePageRef}>
              <PanelTitle icon={<ListChecks size={18} />} title="规则库" />
              <div className="rule-card-list">
                {reviewRules.map((rule) => (
                  <article className={`rule-card ${rule.severity}`} key={rule.id}>
                    <strong>{rule.name}</strong>
                    <span>{rule.category} · {rule.risk_type} · {rule.enabled ? '启用' : '停用'}</span>
                    <p>{rule.suggestion_template}</p>
                    <small>{rule.contract_types.join('、')} / {rule.review_stances.join('、')}</small>
                  </article>
                ))}
                {!reviewRules.length && <p className="empty-state">后端连接后显示真实规则库。</p>}
              </div>
            </section>
          )}

          {activeNav === '规则配置' && (
            <section className="panel page-panel" aria-label="规则配置后台" tabIndex={-1} ref={activePageRef}>
              <div className="admin-rule-header">
                <PanelTitle icon={<Settings2 size={18} />} title="规则配置后台" />
                <button className="secondary-action" type="button" disabled={busy} onClick={loadAdminReviewRules}>刷新规则</button>
              </div>
              <div className="admin-rule-layout">
                <aside className="admin-rule-summary">
                  <strong>规则资产</strong>
                  <span>已发布 {adminReviewRules.filter((rule) => rule.status === 'published').length}</span>
                  <span>启用 {adminReviewRules.filter((rule) => rule.enabled).length}</span>
                  <span>停用 {adminReviewRules.filter((rule) => !rule.enabled).length}</span>
                </aside>
                <div className="admin-rule-list">
                  {adminReviewRules.map((rule) => (
                    <article className={`admin-rule-card ${rule.severity}`} key={rule.id}>
                      <div className="admin-rule-card-head">
                        <div>
                          <strong>{rule.name}</strong>
                          <span>{rule.id} · {rule.rule_type} · {rule.status} · {rule.version}</span>
                        </div>
                        <button className="secondary-action" type="button" disabled={busy} onClick={() => handleToggleAdminRule(rule)}>
                          {rule.enabled ? '停用' : '启用'}
                        </button>
                      </div>
                      <div className="admin-rule-meta">
                        <span>{severityLabel[rule.severity]} · {severityMeaning[rule.severity]}</span>
                        <span>{rule.category} · {rule.risk_type}</span>
                        <span>{rule.contract_types.join('、') || '全部合同'}</span>
                      </div>
                      <p>{rule.suggestion_template}</p>
                      <dl className="parameter-list" aria-label={`${rule.name}运行参数`}>
                        {Object.entries(rule.runtime_parameters ?? {}).length ? Object.entries(rule.runtime_parameters).map(([key, value]) => (
                          <div key={key}>
                            <dt>{key}</dt>
                            <dd>{key}: {String(value)}</dd>
                          </div>
                        )) : (
                          <div>
                            <dt>参数</dt>
                            <dd>暂无运行参数</dd>
                          </div>
                        )}
                      </dl>
                    </article>
                  ))}
                  {!adminReviewRules.length && <p className="empty-state">连接后端后显示可配置规则。后台规则用于发布、停用和管理审查口径。</p>}
                </div>
              </div>
            </section>
          )}

          {activeNav === '审查报告' && (
            <section className="panel page-panel" aria-label="审查报告页面" tabIndex={-1} ref={activePageRef}>
              <div className="report-panel">
                <div>
                  <PanelTitle icon={<Download size={18} />} title="报告预览" />
                  <p>{message}</p>
                </div>
                <pre>{report?.content ?? '运行真实后端流水线后，这里会生成包含审查摘要、合规问题、经营风险、创效机会和修改建议的报告快照。'}</pre>
              </div>
            </section>
          )}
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

function FindingCard({ finding, onReview }: { finding: Finding; onReview: (findingId: string, reviewStatus: string, reviewerComment: string) => void }) {
  const [reviewerComment, setReviewerComment] = useState(finding.reviewer_comment ?? '')
  return (
    <article className={`finding-card ${finding.severity}`}>
      <div className="finding-head">
        <span className="severity-badge">{severityIcon[finding.severity]}{severityLabel[finding.severity]} · {severityMeaning[finding.severity]}</span>
        <small>{finding.risk_type}</small>
      </div>
      <h3>{finding.title}</h3>
      <p>{finding.risk_explanation}</p>
      <blockquote><strong>依据片段</strong>{finding.contract_excerpt || '未定位到合同原文，需人工复核。'}</blockquote>
      <div className="citation-list">
        {(finding.citations ?? []).slice(0, 2).map((citation) => (
          <span key={`${finding.id}-${citation.source_id}`}>{citation.source_title}（{citation.version}）：{citation.snippet}</span>
        ))}
        {!(finding.citations ?? []).length && <span>未检索到可引用依据，需人工复核。</span>}
      </div>
      <label className="review-comment">
        复核意见
        <textarea value={reviewerComment} onChange={(event) => setReviewerComment(event.target.value)} />
      </label>
      <div className="review-actions">
        <button type="button" onClick={() => onReview(finding.id, 'confirmed', reviewerComment)}>确认</button>
        <button type="button" onClick={() => onReview(finding.id, 'rejected', reviewerComment)}>驳回</button>
        <button type="button" onClick={() => onReview(finding.id, 'need_materials', reviewerComment)}>需补材料</button>
      </div>
      <footer>
        <span>{finding.location}</span>
        <strong><CheckCircle2 size={13} />{finding.review_status === 'pending' ? '待复核' : finding.review_status}</strong>
      </footer>
    </article>
  )
}

export default App
