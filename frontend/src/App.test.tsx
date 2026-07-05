import { fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, test } from 'vitest'
import App from './App'

test('renders the controlled RAG review workspace regions', () => {
  render(<App />)

  expect(screen.getByRole('heading', { name: '国企工程合同 AI 审查工作台' })).toBeInTheDocument()
  expect(screen.getAllByText('审查准备').length).toBeGreaterThan(0)
  expect(screen.getByText('项目信息')).toBeInTheDocument()
  expect(screen.getByText('材料完整性')).toBeInTheDocument()
  expect(screen.getByText('解析状态')).toBeInTheDocument()
  expect(screen.getAllByText('上传材料').length).toBeGreaterThan(0)
  expect(screen.getAllByText('合同原文').length).toBeGreaterThan(0)
  expect(screen.getAllByText('风险清单').length).toBeGreaterThan(0)
  expect(screen.getAllByText('创效机会').length).toBeGreaterThan(0)
  expect(screen.getAllByText('知识库').length).toBeGreaterThan(0)
  expect(screen.getAllByText('规则库').length).toBeGreaterThan(0)
  expect(screen.getAllByText('审查报告').length).toBeGreaterThan(0)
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

test('renders the contract reader toolbar and clause navigation', async () => {
  const user = userEvent.setup()
  render(<App />)

  expect(screen.getByRole('region', { name: '合同原文阅读器' })).toBeInTheDocument()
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

  await user.click(screen.getByRole('button', { name: '审查准备' }))

  expect(screen.getByRole('region', { name: '审查准备' })).toHaveFocus()
  expect(screen.getByRole('region', { name: '上传材料' })).toBeInTheDocument()
})

test('blocks review when contract body is empty and no uploaded document exists', async () => {
  const user = userEvent.setup()
  render(<App />)

  fireEvent.change(screen.getByLabelText('合同原文内容'), { target: { value: '' } })
  await user.click(screen.getByRole('button', { name: '运行审查' }))

  expect(await screen.findByText(/请先上传合同正文/)).toBeInTheDocument()
})
