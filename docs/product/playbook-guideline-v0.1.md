# 工程合同 Playbook 编制指南 v0.1

状态：candidate  
适用范围：全国规则基线；施工总承包、专业分包、材料设备采购；甲乙双方审查

## 1. 定位

Playbook 是组织审查标准，不是模型提示词集合。每条规则必须同时说明适用范围、触发事实、例外、证据要求、首选条款、退让条款、不可接受立场、审批角色和依据来源。

规则只负责表达已经确认的业务标准。模型可以发现候选事实或草拟文字，但不能自行创造规则、修改阈值或把历史个案升级为组织政策。

## 2. 规则字段

- rule_id：稳定且不复用，格式 `PB-COM-001` 等。
- version：首版为 `v0.1`。
- name、scope_group。
- contract_types、review_stances、materials。
- category、severity、decision_class。
- trigger：可验证的事实条件，不使用“存在较大风险”等循环描述。
- exceptions：不触发或需要调整的情况。
- preferred_clause：当前立场的首选方案。
- fallback_clause：可接受退让方案。
- prohibited_position：不可接受结果。
- approval_role：接受偏离时所需角色。
- basis_sources：只能引用 sources manifest 中登记的来源。
- evidence_requirements：形成结论前必须找到的材料和原文。
- positive_example、negative_example。
- status：candidate、published、disabled、superseded。

## 3. 编制原则

1. 强制性规则、全国政策要求、示范文本惯例和组织谈判偏好必须区分。
2. 甲方和乙方立场分别描述，不把谈判偏好包装成法律结论。
3. 事实、风险、依据和建议分别记录。
4. 一个规则只表达一个主要判断；复杂情况使用多个条件，不拆成重复规则。
5. 规则必须有正例、负例和困难案例。
6. 证据不足时输出补材料或人工复核，不猜测。
7. 征求意见稿、地方文件或失效依据不得支持全国基线结论。

## 4. 审查优先顺序

1. 合同主体、授权、招采一致性和效力。
2. 价款、付款、结算、税票、质保金和担保。
3. 范围、工期、质量、安全、验收和风险转移。
4. 变更、签证、索赔、违约、责任限制和争议解决。
5. 合同类型专属规则及创效机会。

## 5. 审批原则

- absolute_redline：法务负责人和业务授权人共同批准后方可例外，强制性规定不得通过内部审批规避。
- conditional_redline：满足补偿、担保、材料或上级审批条件后接受。
- negotiable：经合同负责人确认可采用 fallback。
- opportunity：业务决定是否采纳。
- information：完成材料确认后关闭或升级。

## 6. 版本管理

- `v0.1` 只有在校准案例无悬而未决项后才能发布。
- 来源失效、规则阈值变化或适用范围变化必须创建新版本。
- 发布前运行 Golden Set 回归；影响 high/medium 规则时必须人工复核退化案例。
- 历史规则保留，不能删除导致旧报告无法解释。
