# Golden v0.1 candidate

本目录是专家标注前的候选集，不是已冻结 Golden Set。`golden-v0.1.jsonl`、qrels、agreement 和 frozen manifest 只能在 A/B 双盲标、C 裁决及一致性门槛全部通过后生成。

## 可复现生成

从仓库根目录生成机器可读候选集和 20 份构造合同：

```bash
python backend/scripts/generate_task2_candidate.py
pytest -q backend/tests/test_task2_artifacts.py
```

工作簿使用 Codex 工作区提供的 `@oai/artifact-tool` 生成。依赖路径由 `codex_app__load_workspace_dependencies` 返回；在该 Node runtime 可解析依赖后运行：

```bash
TASK2_ROOT="$PWD" CODEX_NODE_MODULES="<load_workspace_dependencies 返回的 node_modules>" \
  node evaluation/golden-v0.1/tools/generate_annotation_workbooks.mjs
```

五份 XLSX 输出到 `outputs/task2-playbook-golden-v0.1/`。按计划，XLSX 不提交到仓库；仓库只保存生成脚本、结构和 SHA-256 清单。每次重新导出后必须更新 `annotation-pack-manifest.json` 并完成逐表视觉检查。

## 专家检查点

1. 三名专家共同完成 20 条 calibration。
2. A/B 独立填写各自 200 条 Case Queue，不得交换答案。
3. 数据管理员比较 A/B，仅将分歧写入 C 的 Adjudication Queue。
4. C 裁决全部分歧，保留 A/B 原始文件。
5. 只有二值 kappa、weighted kappa、证据 token IoU 和完整性门槛全部通过，才能创建第四个 freeze 提交。

图像型 PDF 的期望处置是 OCR 或人工转交；不得把空文本解析伪装成识别成功。2025 年征求意见稿只可作为禁止依据或困难负例。
