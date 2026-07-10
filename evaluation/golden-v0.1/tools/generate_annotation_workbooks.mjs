import fs from "node:fs/promises";
import path from "node:path";
import { pathToFileURL } from "node:url";

let artifactTool;
try {
  artifactTool = await import("@oai/artifact-tool");
} catch (error) {
  const nodeModules = process.env.CODEX_NODE_MODULES;
  if (!nodeModules) {
    throw new Error("Cannot resolve @oai/artifact-tool; set CODEX_NODE_MODULES to the bundled node_modules path.", { cause: error });
  }
  artifactTool = await import(pathToFileURL(path.join(nodeModules, "@oai/artifact-tool/dist/artifact_tool.mjs")).href);
}
const { SpreadsheetFile, Workbook } = artifactTool;

const root = process.env.TASK2_ROOT || process.cwd();
const datasetDir = path.join(root, "evaluation/golden-v0.1");
const outputDir = path.join(root, "outputs/task2-playbook-golden-v0.1");
const qaDir = "/tmp/task2-spreadsheet-qa";
await fs.mkdir(outputDir, { recursive: true });
await fs.mkdir(qaDir, { recursive: true });

const readJson = async (file) => JSON.parse(await fs.readFile(file, "utf8"));
const readJsonl = async (file) => (await fs.readFile(file, "utf8")).trim().split("\n").filter(Boolean).map(JSON.parse);
const cases = await readJsonl(path.join(datasetDir, "golden-v0.1-candidate.jsonl"));
const calibration = await readJsonl(path.join(datasetDir, "golden-v0.0-calibration.jsonl"));
const sources = (await readJson(path.join(datasetDir, "sources-manifest.json"))).sources;
const contracts = (await readJson(path.join(datasetDir, "contracts-manifest.json"))).contracts;
const contractMap = new Map(contracts.map((item) => [item.contract_id, item]));

const palette = {
  navy: "#18324A",
  blue: "#246B9E",
  pale: "#EAF2F8",
  editable: "#FFF4CC",
  green: "#E5F4EA",
  gray: "#F4F6F7",
  white: "#FFFFFF",
  red: "#FCE8E6",
  line: "#CCD6DD",
};

function deterministicOrder(rows, salt) {
  return [...rows].sort((a, b) => `${salt}-${a.case_id}`.localeCompare(`${salt}-${b.case_id}`));
}

function addTitle(sheet, title, subtitle, lastColumn) {
  sheet.showGridLines = false;
  sheet.mergeCells(`A1:${lastColumn}1`);
  sheet.mergeCells(`A2:${lastColumn}2`);
  sheet.getRange("A1").values = [[title]];
  sheet.getRange("A2").values = [[subtitle]];
  sheet.getRange(`A1:${lastColumn}1`).format = {
    fill: palette.navy,
    font: { bold: true, color: palette.white, size: 16 },
    verticalAlignment: "center",
  };
  sheet.getRange(`A2:${lastColumn}2`).format = {
    fill: palette.pale,
    font: { color: palette.navy, italic: true },
    wrapText: true,
  };
  sheet.getRange("A1").format.rowHeight = 30;
  sheet.getRange("A2").format.rowHeight = 36;
}

function styleHeader(range) {
  range.format = {
    fill: palette.blue,
    font: { bold: true, color: palette.white },
    wrapText: true,
    verticalAlignment: "center",
    borders: { preset: "all", style: "thin", color: palette.line },
  };
  range.format.rowHeight = 32;
}

function styleBody(range) {
  range.format = {
    verticalAlignment: "top",
    wrapText: true,
    borders: { preset: "inside", style: "thin", color: palette.line },
  };
}

function addInstructions(workbook, role, caseCount, isAdjudicator = false) {
  const isCalibration = role === "共同校准";
  const sheet = workbook.worksheets.add("Instructions");
  addTitle(sheet, `Task 2 合同审查标注包 - ${role}`, "全国规则基线｜候选集，不得据此宣称已冻结", "H");
  const rows = [
    ["项目", "说明"],
    ["当前状态", isAdjudicator ? "等待 A/B 回传后生成分歧队列" : isCalibration ? `待三名专家共同校准，共 ${caseCount} 条` : `待独立标注，共 ${caseCount} 条`],
    ["保密与独立", isAdjudicator ? "仅裁决分歧，不覆盖 A/B 原始意见" : isCalibration ? "共同讨论定义与边界；校准结果不进入正式200条，也不计入kappa" : "不得查看另一名标注员答案、split、草拟金标或当前系统排名"],
    ["相关性", "3=必要依据；2=有效支持；1=主题相关；0=不相关/不适用"],
    ["无答案", "仅当冻结语料不存在任何 grade 2 或 3 依据时选择 true"],
    ["证据", "填写页码、条款号和起止范围；不能定位时说明原因并转人工"],
    ["人工转交", "high、无依据、冲突、缺材料、版本不明或AI生成条款必须为 true"],
    ["提交要求", "所有黄色单元格为可编辑字段；reason 必填且保持简短可审计"],
  ];
  sheet.getRange(`A4:B${3 + rows.length}`).values = rows;
  styleHeader(sheet.getRange("A4:B4"));
  styleBody(sheet.getRange(`A5:B${3 + rows.length}`));
  sheet.getRange("A4:A12").format.columnWidth = 20;
  sheet.getRange("B4:B12").format.columnWidth = 84;
  sheet.freezePanes.freezeRows(4);
}

function addSourceIndex(workbook) {
  const sheet = workbook.worksheets.add("Source Index");
  addTitle(sheet, "全国规则来源索引", "仅官方来源；征求意见稿不得作为现行有效依据", "K");
  const headers = ["source_id", "title", "issuer", "document_no", "version", "effective_from", "status", "contract_types", "url", "sha256", "retrieval_status"];
  const rows = sources.map((source) => [
    source.source_id, source.title, source.issuer, source.document_no, source.version,
    source.effective_from ?? "", source.status, source.applicable_contract_types.join("、"),
    source.url, source.content_sha256 ?? "", source.retrieval_status,
  ]);
  sheet.getRange(`A4:K${4 + rows.length}`).values = [headers, ...rows];
  styleHeader(sheet.getRange("A4:K4"));
  styleBody(sheet.getRange(`A5:K${4 + rows.length}`));
  sheet.getRange("A:A").format.columnWidth = 25;
  sheet.getRange("B:B").format.columnWidth = 38;
  sheet.getRange("C:H").format.columnWidth = 19;
  sheet.getRange("I:I").format.columnWidth = 55;
  sheet.getRange("J:K").format.columnWidth = 35;
  sheet.freezePanes.freezeRows(4);
}

function addLabelDictionary(workbook) {
  const sheet = workbook.worksheets.add("Label Dictionary");
  addTitle(sheet, "标注词典", "所有工作簿使用相同枚举和冻结门槛", "D");
  const rows = [
    ["字段", "允许值", "含义", "必填条件"],
    ["relevance_grade", "0 / 1 / 2 / 3", "不相关 / 主题相关 / 有效支持 / 必要依据", "knowledge/evidence"],
    ["applicable", "yes / no / uncertain", "是否适用于当前合同、立场、日期", "全部"],
    ["no_answer", "true / false", "冻结语料中是否无有效答案", "knowledge"],
    ["expected_trigger", "true / false / uncertain", "规则是否应触发", "finding"],
    ["risk_category", "合规 / 经营 / 财务 / 履约 / 法律 / 管理 / 创效机会", "主风险分类", "finding"],
    ["severity", "high / medium / low / info", "风险等级", "finding"],
    ["requires_human_review", "true / false", "是否必须人工复核", "全部"],
    ["reason", "简短文本", "证据和判断理由，不记录隐藏思维链", "全部"],
  ];
  sheet.getRange(`A4:D${3 + rows.length}`).values = rows;
  styleHeader(sheet.getRange("A4:D4"));
  styleBody(sheet.getRange(`A5:D${3 + rows.length}`));
  sheet.getRange("A:A").format.columnWidth = 28;
  sheet.getRange("B:B").format.columnWidth = 46;
  sheet.getRange("C:C").format.columnWidth = 55;
  sheet.getRange("D:D").format.columnWidth = 18;
  sheet.freezePanes.freezeRows(4);
}

function caseRows(rows) {
  return rows.map((item) => {
    const contract = contractMap.get(item.contract_id);
    return [
      item.case_id, item.case_type, item.contract_id, contract?.relative_path ?? "",
      contractMap.get(item.related_contract_id)?.relative_path ?? "", item.contract_type, item.review_stance, item.rule_id,
      item.query_text ?? item.question, (item.candidate_source_ids ?? []).join("、"),
      "", "", "", "", "", "", "", "", "", "", "", "",
    ];
  });
}

const queueHeaders = [
  "case_id", "case_type", "contract_id", "contract_file", "related_contract_file", "contract_type", "review_stance", "rule_id", "query",
  "candidate_sources", "relevance_grade", "applicable", "no_answer", "evidence_page", "evidence_clause",
  "evidence_start", "evidence_end", "expected_trigger", "risk_category", "severity", "requires_human_review", "reason",
];

function addCaseQueue(workbook, title, subtitle, rows) {
  const sheet = workbook.worksheets.add("Case Queue");
  addTitle(sheet, title, subtitle, "V");
  const values = caseRows(rows);
  sheet.getRange(`A4:V${4 + values.length}`).values = [queueHeaders, ...values];
  styleHeader(sheet.getRange("A4:V4"));
  styleBody(sheet.getRange(`A5:V${4 + values.length}`));
  sheet.getRange(`K5:V${4 + values.length}`).format.fill = palette.editable;
  sheet.getRange("A:A").format.columnWidth = 15;
  sheet.getRange("B:B").format.columnWidth = 20;
  sheet.getRange("C:C").format.columnWidth = 14;
  sheet.getRange("D:D").format.columnWidth = 28;
  sheet.getRange("E:E").format.columnWidth = 28;
  sheet.getRange("F:H").format.columnWidth = 20;
  sheet.getRange("I:I").format.columnWidth = 60;
  sheet.getRange("J:J").format.columnWidth = 34;
  sheet.getRange("K:U").format.columnWidth = 18;
  sheet.getRange("V:V").format.columnWidth = 48;
  sheet.getRange(`K5:K${4 + values.length}`).dataValidation = { rule: { type: "list", values: ["0", "1", "2", "3"] } };
  sheet.getRange(`L5:L${4 + values.length}`).dataValidation = { rule: { type: "list", values: ["yes", "no", "uncertain"] } };
  sheet.getRange(`M5:M${4 + values.length}`).dataValidation = { rule: { type: "list", values: ["true", "false"] } };
  sheet.getRange(`R5:R${4 + values.length}`).dataValidation = { rule: { type: "list", values: ["true", "false", "uncertain"] } };
  sheet.getRange(`S5:S${4 + values.length}`).dataValidation = { rule: { type: "list", values: ["合规", "经营", "财务", "履约", "法律", "管理", "创效机会"] } };
  sheet.getRange(`T5:T${4 + values.length}`).dataValidation = { rule: { type: "list", values: ["high", "medium", "low", "info"] } };
  sheet.getRange(`U5:U${4 + values.length}`).dataValidation = { rule: { type: "list", values: ["true", "false"] } };
  sheet.freezePanes.freezeRows(4);
  sheet.freezePanes.freezeColumns(2);
}

async function exportAndQa(workbook, fileName, sheetRanges) {
  const result = await SpreadsheetFile.exportXlsx(workbook);
  await result.save(path.join(outputDir, fileName));
  const overview = await workbook.inspect({ kind: "sheet", include: "id,name", maxChars: 3000 });
  console.log(fileName, overview.ndjson);
  const errors = await workbook.inspect({ kind: "match", searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A", options: { useRegex: true, maxResults: 100 }, summary: `${fileName} formula errors` });
  console.log(errors.ndjson);
  for (const [sheetName, range] of Object.entries(sheetRanges)) {
    const preview = await workbook.render({ sheetName, range, scale: 1, format: "png" });
    await fs.writeFile(path.join(qaDir, `${fileName}-${sheetName}.png`), new Uint8Array(await preview.arrayBuffer()));
  }
}

async function buildAnnotationWorkbook(fileName, role, rows, subtitle) {
  const workbook = Workbook.create();
  addInstructions(workbook, role, rows.length);
  addCaseQueue(workbook, `${role} 标注队列`, subtitle, rows);
  addSourceIndex(workbook);
  addLabelDictionary(workbook);
  await exportAndQa(workbook, fileName, {
    "Instructions": "A1:H12",
    "Case Queue": "A1:V25",
    "Source Index": "A1:K15",
    "Label Dictionary": "A1:D13",
  });
}

await buildAnnotationWorkbook("Task2-Calibration.xlsx", "共同校准", calibration, "20 条校准案例｜不进入正式200条，不计入kappa");
await buildAnnotationWorkbook("Task2-Annotator-A.xlsx", "标注员 A", deterministicOrder(cases, "A"), "200 条独立盲标｜不得与B讨论");
await buildAnnotationWorkbook("Task2-Annotator-B.xlsx", "标注员 B", deterministicOrder(cases, "B-reverse").reverse(), "200 条独立盲标｜不得与A讨论");

{
  const workbook = Workbook.create();
  addInstructions(workbook, "裁决员 C", 0, true);
  const sheet = workbook.worksheets.add("Adjudication Queue");
  addTitle(sheet, "裁决员 C 分歧队列", "A/B 回传前保持为空；只导入不一致案例", "R");
  const headers = ["case_id", "A_grade", "B_grade", "A_applicable", "B_applicable", "A_no_answer", "B_no_answer", "A_trigger", "B_trigger", "A_evidence", "B_evidence", "A_reason", "B_reason", "decision", "final_grade", "final_applicable", "final_trigger", "adjudication_reason"];
  sheet.getRange("A4:R4").values = [headers];
  styleHeader(sheet.getRange("A4:R4"));
  sheet.getRange("N5:R204").format.fill = palette.editable;
  sheet.getRange("A:R").format.columnWidth = 18;
  sheet.getRange("J:M").format.columnWidth = 35;
  sheet.getRange("R:R").format.columnWidth = 48;
  sheet.freezePanes.freezeRows(4);
  addSourceIndex(workbook);
  addLabelDictionary(workbook);
  await exportAndQa(workbook, "Task2-Adjudicator-C.xlsx", {
    "Instructions": "A1:H12",
    "Adjudication Queue": "A1:R12",
    "Source Index": "A1:K15",
    "Label Dictionary": "A1:D13",
  });
}

{
  const workbook = Workbook.create();
  const status = workbook.worksheets.add("Status");
  addTitle(status, "Task 2 标注状态汇总", "候选集；所有指标等待专家实际提交", "F");
  const rows = [
    ["项目", "当前值", "冻结门槛", "状态"],
    ["正式案例", 200, 200, "已准备"],
    ["A完成率", 0, 1, "等待"],
    ["B完成率", 0, 1, "等待"],
    ["二值kappa", "", 0.75, "等待"],
    ["weighted kappa", "", 0.75, "等待"],
    ["证据IoU中位数", "", 0.8, "等待"],
    ["未裁决分歧", "", 0, "等待"],
    ["数据集状态", "candidate", "frozen", "不可冻结"],
  ];
  status.getRange(`A4:D${3 + rows.length}`).values = rows;
  styleHeader(status.getRange("A4:D4"));
  styleBody(status.getRange(`A5:D${3 + rows.length}`));
  status.getRange("A:A").format.columnWidth = 28;
  status.getRange("B:C").format.columnWidth = 20;
  status.getRange("D:D").format.columnWidth = 24;
  status.getRange("D5:D12").format.fill = palette.editable;
  const inventory = workbook.worksheets.add("File Inventory");
  addTitle(inventory, "标注文件清单", "回传文件必须保持case_id不变", "C");
  const files = [
    ["文件", "用途", "状态"],
    ["Task2-Calibration.xlsx", "共同校准20条", "已生成"],
    ["Task2-Annotator-A.xlsx", "A独立盲标200条", "待填写"],
    ["Task2-Annotator-B.xlsx", "B独立盲标200条", "待填写"],
    ["Task2-Adjudicator-C.xlsx", "仅裁决A/B分歧", "等待A/B"],
    ["Task2-Annotation-Summary.xlsx", "记录完成率与一致性门槛", "candidate"],
  ];
  inventory.getRange("A4:C9").values = files;
  styleHeader(inventory.getRange("A4:C4"));
  styleBody(inventory.getRange("A5:C9"));
  inventory.getRange("A:A").format.columnWidth = 38;
  inventory.getRange("B:B").format.columnWidth = 48;
  inventory.getRange("C:C").format.columnWidth = 20;
  await exportAndQa(workbook, "Task2-Annotation-Summary.xlsx", {
    "Status": "A1:F13",
    "File Inventory": "A1:C9",
  });
}
