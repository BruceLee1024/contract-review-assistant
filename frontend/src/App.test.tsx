import { fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, test, vi } from 'vitest'
import App from './App'

afterEach(() => {
  vi.restoreAllMocks()
})

function jsonResponse(body: unknown) {
  return Promise.resolve(new Response(JSON.stringify(body), { status: 200, headers: { 'Content-Type': 'application/json' } }))
}

test('renders the controlled RAG review workspace regions', () => {
  render(<App />)

  expect(screen.getByRole('heading', { name: '国企工程合同 AI 审查工作台' })).toBeInTheDocument()
  expect(screen.getByRole('region', { name: '审查准备' })).toBeInTheDocument()
  expect(screen.getByText('项目信息')).toBeInTheDocument()
  expect(screen.getByText('材料完整性')).toBeInTheDocument()
  expect(screen.getAllByText('解析状态').length).toBeGreaterThan(0)
  expect(screen.getByTestId('prep-flow')).toHaveAttribute('data-layout', 'horizontal-sections')
  expect(screen.getAllByText('上传材料').length).toBeGreaterThan(0)
  expect(screen.queryByRole('region', { name: '合同原文阅读器' })).not.toBeInTheDocument()
  expect(screen.queryByRole('region', { name: '风险清单页面' })).not.toBeInTheDocument()
})

test('merges review task and upload materials into one preparation nav item', () => {
  render(<App />)

  const nav = screen.getByRole('navigation', { name: '主导航菜单' })

  expect(within(nav).getByRole('button', { name: '审查准备' })).toBeInTheDocument()
  expect(within(nav).queryByRole('button', { name: '审查任务' })).not.toBeInTheDocument()
  expect(within(nav).queryByRole('button', { name: '上传材料' })).not.toBeInTheDocument()
})

test('renders seven material management rows', () => {
  render(<App />)

  expect(screen.getByRole('region', { name: '上传材料' })).toBeInTheDocument()
  expect(screen.getAllByTestId('material-row')).toHaveLength(7)
  expect(screen.getByText('必传')).toBeInTheDocument()
  expect(screen.getAllByText('建议').length).toBeGreaterThanOrEqual(6)
})

test('preparation page uses horizontal project fields and one centralized material upload control', () => {
  render(<App />)

  const projectFields = screen.getByTestId('project-info-fields')
  const materialRegion = screen.getByRole('region', { name: '上传材料' })

  expect(projectFields).toHaveAttribute('data-layout', 'horizontal')
  expect(within(projectFields).getByLabelText('项目名称')).toBeInTheDocument()
  expect(within(projectFields).getByLabelText('合同类型')).toBeInTheDocument()
  expect(within(projectFields).getByLabelText('审查立场')).toBeInTheDocument()
  expect(within(materialRegion).getByLabelText('上传材料类型')).toBeInTheDocument()
  expect(within(materialRegion).getByLabelText('批量上传材料')).toBeInTheDocument()
  expect(within(materialRegion).getByRole('table', { name: '材料完整性清单' })).toBeInTheDocument()
  expect(within(materialRegion).queryAllByText(/^上传$/)).toHaveLength(0)
})

test('renders the contract reader toolbar and clause navigation', async () => {
  const user = userEvent.setup()
  render(<App />)

  await user.click(screen.getByRole('button', { name: '合同原文' }))

  expect(screen.getByRole('region', { name: '合同原文阅读器' })).toBeInTheDocument()
  expect(screen.queryByRole('region', { name: '审查准备' })).not.toBeInTheDocument()
  expect(screen.getByRole('button', { name: '上一页' })).toBeInTheDocument()
  expect(screen.getByRole('button', { name: '下一页' })).toBeInTheDocument()
  expect(screen.getByRole('button', { name: '放大' })).toBeInTheDocument()
  expect(screen.getByPlaceholderText('搜索条款、关键词')).toBeInTheDocument()
  expect(screen.getByRole('navigation', { name: '条款导航' })).toBeInTheDocument()
  expect(screen.getAllByText('第七条 合同价款与支付')).toHaveLength(2)

  await user.type(screen.getByPlaceholderText('搜索条款、关键词'), '进度款')

  expect(screen.getByText('当前关键词：进度款')).toBeInTheDocument()
})

test('preparation navigation focuses the preparation region', async () => {
  const user = userEvent.setup()
  render(<App />)

  await user.click(screen.getByRole('button', { name: '合同原文' }))
  await user.click(screen.getByRole('button', { name: '审查准备' }))

  expect(screen.getByRole('region', { name: '审查准备' })).toHaveFocus()
  expect(screen.getByRole('region', { name: '上传材料' })).toBeInTheDocument()
})

test('left navigation switches between standalone module pages', async () => {
  const user = userEvent.setup()
  render(<App />)

  await user.click(screen.getByRole('button', { name: '风险清单' }))

  expect(screen.getByRole('region', { name: '风险清单页面' })).toBeInTheDocument()
  expect(screen.queryByRole('region', { name: '审查准备' })).not.toBeInTheDocument()
  expect(screen.queryByRole('region', { name: '合同原文阅读器' })).not.toBeInTheDocument()

  await user.click(screen.getByRole('button', { name: '审查报告' }))

  expect(screen.getByRole('region', { name: '审查报告页面' })).toBeInTheDocument()
  expect(screen.queryByRole('region', { name: '风险清单页面' })).not.toBeInTheDocument()
})

test('blocks review when contract body is empty and no uploaded document exists', async () => {
  const user = userEvent.setup()
  vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response('offline', { status: 500 }))
  render(<App />)

  await user.click(screen.getByRole('button', { name: '合同原文' }))
  fireEvent.change(screen.getByLabelText('合同原文内容'), { target: { value: '' } })
  await user.click(screen.getByRole('button', { name: '运行审查' }))

  expect(await screen.findByText(/请先上传合同正文/)).toBeInTheDocument()
  expect(screen.getByRole('region', { name: '上传材料' })).toHaveFocus()
})

test('creates review task with editable project information payload', async () => {
  const user = userEvent.setup()
  const requests: Array<{ url: string; init?: RequestInit }> = []
  vi.spyOn(globalThis, 'fetch').mockImplementation((url, init) => {
    requests.push({ url: String(url), init })
    if (String(url).endsWith('/review-tasks') && init?.method === 'POST') {
      return jsonResponse({
        id: 'task_custom',
        project_name: JSON.parse(String(init.body)).project_name,
        contract_type: JSON.parse(String(init.body)).contract_type,
        review_stance: JSON.parse(String(init.body)).review_stance,
        created_by: JSON.parse(String(init.body)).created_by,
        status: 'created',
      })
    }
    if (String(url).endsWith('/review-tasks')) return jsonResponse([])
    if (String(url).endsWith('/knowledge-sources')) return jsonResponse([])
    if (String(url).endsWith('/review-rules')) return jsonResponse([])
    return jsonResponse([])
  })
  render(<App />)

  await user.clear(screen.getByLabelText('项目名称'))
  await user.type(screen.getByLabelText('项目名称'), '市政道路合同')
  await user.clear(screen.getByLabelText('创建人'))
  await user.type(screen.getByLabelText('创建人'), '法务部')
  await user.selectOptions(screen.getByLabelText('合同类型'), '专业分包合同')
  await user.selectOptions(screen.getByLabelText('审查立场'), '乙方审查')
  await user.click(screen.getByRole('button', { name: '创建任务' }))

  const createRequest = requests.find((request) => request.init?.method === 'POST' && request.url.endsWith('/review-tasks'))
  expect(createRequest).toBeTruthy()
  expect(JSON.parse(String(createRequest?.init?.body))).toMatchObject({
    project_name: '市政道路合同',
    created_by: '法务部',
    contract_type: '专业分包合同',
    review_stance: '乙方审查',
  })
})

test('renders knowledge sources and review rules from backend APIs', async () => {
  const user = userEvent.setup()
  vi.spyOn(globalThis, 'fetch').mockImplementation((url) => {
    if (String(url).endsWith('/review-tasks')) return jsonResponse([])
    if (String(url).endsWith('/knowledge-sources')) {
      return jsonResponse([
        {
          id: 'reg_183',
          category: 'regulation',
          title: '财建〔2022〕183号',
          version: '2022-08-01',
          effective: true,
          contract_types: ['施工合同'],
          review_stances: ['甲方审查'],
          text: '进度款支付应不低于80%。',
        },
      ])
    }
    if (String(url).endsWith('/review-rules')) {
      return jsonResponse([
        {
          id: 'progress-payment-ratio',
          name: '进度款支付比例审查',
          category: '经营风险',
          contract_types: ['施工合同'],
          review_stances: ['甲方审查'],
          severity: 'orange',
          risk_type: '回款风险',
          basis_query: '进度款 支付比例',
          suggestion_template: '建议调整至80%。',
          enabled: true,
        },
      ])
    }
    return jsonResponse([])
  })
  render(<App />)

  await user.click(screen.getByRole('button', { name: '知识库' }))
  expect(await screen.findByText('财建〔2022〕183号')).toBeInTheDocument()
  expect(screen.getByText(/进度款支付应不低于80%/)).toBeInTheDocument()

  await user.click(screen.getByRole('button', { name: '规则库' }))
  expect(await screen.findByText('进度款支付比例审查')).toBeInTheDocument()
  expect(screen.getByText('建议调整至80%。')).toBeInTheDocument()
})

test('admin rule configuration page lists backend rules and updates enable status', async () => {
  const user = userEvent.setup()
  const requests: Array<{ url: string; init?: RequestInit }> = []
  vi.spyOn(globalThis, 'fetch').mockImplementation((url, init) => {
    requests.push({ url: String(url), init })
    if (String(url).endsWith('/review-tasks')) return jsonResponse([])
    if (String(url).endsWith('/knowledge-sources')) return jsonResponse([])
    if (String(url).endsWith('/admin/review-rules')) {
      return jsonResponse([
        {
          id: 'progress-payment-ratio',
          name: '进度款支付比例审查',
          category: '经营风险',
          contract_types: ['施工合同'],
          review_stances: ['甲方审查'],
          severity: 'orange',
          risk_type: '回款风险',
          basis_query: '进度款 支付比例 80%',
          suggestion_template: '建议调整至80%。',
          enabled: true,
          rule_type: 'threshold',
          runtime_parameters: { minimum_progress_payment_ratio: 0.8 },
          status: 'published',
          version: 'v1',
          updated_by: 'admin',
        },
      ])
    }
    if (String(url).endsWith('/admin/review-rules/progress-payment-ratio') && init?.method === 'PATCH') {
      return jsonResponse({
        id: 'progress-payment-ratio',
        name: '进度款支付比例审查',
        category: '经营风险',
        contract_types: ['施工合同'],
        review_stances: ['甲方审查'],
        severity: 'orange',
        risk_type: '回款风险',
        basis_query: '进度款 支付比例 80%',
        suggestion_template: '建议调整至80%。',
        enabled: false,
        rule_type: 'threshold',
        runtime_parameters: { minimum_progress_payment_ratio: 0.8 },
        status: 'published',
        version: 'v1',
        updated_by: 'admin',
      })
    }
    if (String(url).endsWith('/review-rules')) return jsonResponse([])
    return jsonResponse([])
  })
  render(<App />)

  await user.click(screen.getByRole('button', { name: '规则配置' }))

  expect(await screen.findByRole('region', { name: '规则配置后台' })).toBeInTheDocument()
  expect(await screen.findByText('进度款支付比例审查')).toBeInTheDocument()
  expect(screen.getByText('minimum_progress_payment_ratio: 0.8')).toBeInTheDocument()

  await user.click(screen.getByRole('button', { name: '停用' }))

  const patchRequest = requests.find((request) => request.url.endsWith('/admin/review-rules/progress-payment-ratio') && request.init?.method === 'PATCH')
  expect(patchRequest).toBeTruthy()
  expect(JSON.parse(String(patchRequest?.init?.body))).toMatchObject({ enabled: false })
  expect(await screen.findByText(/规则已停用/)).toBeInTheDocument()
})

test('review action patches finding status with reviewer comment', async () => {
  const user = userEvent.setup()
  const requests: Array<{ url: string; init?: RequestInit }> = []
  vi.spyOn(globalThis, 'fetch').mockImplementation((url, init) => {
    requests.push({ url: String(url), init })
    if (String(url).includes('/findings/') && init?.method === 'PATCH') {
      return jsonResponse({
        id: 'demo-1',
        rule_id: 'progress-payment-ratio',
        title: '进度款支付比例偏低',
        category: '经营风险',
        risk_type: '回款风险 / 合规关注',
        severity: 'orange',
        contract_excerpt: '进度款支付70%',
        location: '第7条',
        basis: '财建〔2022〕183号',
        risk_explanation: '比例偏低。',
        recommendation: '调整至80%。',
        review_status: JSON.parse(String(init.body)).review_status,
        reviewer_comment: JSON.parse(String(init.body)).reviewer_comment,
      })
    }
    return Promise.resolve(new Response('offline', { status: 500 }))
  })
  render(<App />)

  await user.click(screen.getByRole('button', { name: '风险清单' }))
  await user.type(screen.getAllByLabelText('复核意见')[0], '已确认需要调整。')
  await user.click(screen.getAllByRole('button', { name: '确认' })[0])

  const reviewRequest = requests.find((request) => request.init?.method === 'PATCH')
  expect(reviewRequest).toBeTruthy()
  expect(JSON.parse(String(reviewRequest?.init?.body))).toMatchObject({
    review_status: 'confirmed',
    reviewer_comment: '已确认需要调整。',
  })
})
