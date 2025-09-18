# 自定义微信聊天分析提示词

## 使用说明
本模板提供灵活的自定义分析功能，您可以根据具体需求调整参数。

## 可配置参数

### 基础参数
- **时间范围**: 
  - 单日：`date: "YYYY-MM-DD"`
  - 日期区间：`start_date: "YYYY-MM-DD", end_date: "YYYY-MM-DD"`
  - 相对时间：`last_n_days: 7`

- **数据范围**:
  - 指定群组：`groups: ["群名1", "群名2"]`
  - 指定联系人：`contacts: ["联系人1", "联系人2"]`
  - 全部数据：`scope: "all"`

- **分析类型**:
  - 关键词分析：`analysis_type: "keywords"`
  - 情感分析：`analysis_type: "sentiment"`
  - 社交网络：`analysis_type: "social"`
  - 综合分析：`analysis_type: "comprehensive"`

## 预设分析场景

### 场景1：项目进度追踪
```yaml
目标: 追踪特定项目的进度和问题
参数:
  time_range: last_7_days
  groups: ["项目管理群", "技术讨论组"]
  keywords: ["进度", "延期", "问题", "解决", "完成"]
  focus:
    - 任务完成情况
    - 遇到的障碍
    - 资源需求
    - 风险识别
```

### 场景2：客户沟通分析
```yaml
目标: 分析客户沟通质量和满意度
参数:
  time_range: last_30_days
  contacts: ["客户A", "客户B", "客户C"]
  analysis:
    - 响应时间统计
    - 情感倾向分析
    - 问题解决率
    - 满意度评估
```

### 场景3：团队协作效率
```yaml
目标: 评估团队协作效率和沟通质量
参数:
  time_range: last_14_days
  scope: all_groups
  metrics:
    - 信息流转效率
    - 决策响应时间
    - 协作密度矩阵
    - 沟通瓶颈识别
```

### 场景4：舆情监测
```yaml
目标: 监测特定话题的讨论情况
参数:
  keywords: ["关键词1", "关键词2", "关键词3"]
  time_range: last_3_days
  analysis:
    - 话题热度趋势
    - 观点分布分析
    - 意见领袖识别
    - 传播路径追踪
```

## 分析执行模板

### Step 1: 数据收集
```javascript
// 根据配置参数收集数据
const data = await collectData({
  timeRange: params.time_range,
  scope: params.scope,
  filters: params.filters
});
```

### Step 2: 数据预处理
```javascript
// 数据清洗和标准化
const processedData = preprocess(data, {
  removeEmoji: false,
  normalizeTime: true,
  groupBySession: true
});
```

### Step 3: 核心分析
```javascript
// 执行指定的分析类型
const results = await analyze(processedData, {
  type: params.analysis_type,
  algorithms: params.algorithms,
  threshold: params.threshold
});
```

### Step 4: 报告生成
```javascript
// 生成定制化报告
const report = generateReport(results, {
  format: params.output_format,
  template: params.template,
  visualizations: params.include_charts
});
```

## 高级分析选项

### 1. 时序分析
- **消息频率分析**: 按小时/天/周的消息分布
- **活跃周期识别**: 发现固定的活跃模式
- **趋势预测**: 基于历史数据预测未来趋势

### 2. 内容分析
- **主题建模**: LDA主题模型提取
- **实体识别**: 人名、地名、组织名提取
- **意图识别**: 识别询问、通知、请求等意图

### 3. 关系分析
- **社交图谱**: 构建人员互动网络
- **影响力分析**: 识别关键节点和意见领袖
- **小团体发现**: 识别紧密协作的小组

### 4. 异常检测
- **行为异常**: 识别异常的沟通模式
- **内容异常**: 发现异常的讨论话题
- **时间异常**: 检测异常的活跃时段

## 输出格式选项

### 1. 标准报告
```markdown
# 分析报告标题

## 执行摘要
- 关键发现1
- 关键发现2
- 关键发现3

## 详细分析
### 分析维度1
[详细内容]

### 分析维度2
[详细内容]

## 结论与建议
[总结和行动建议]
```

### 2. 数据仪表板
```html
<!-- 交互式HTML仪表板 -->
<dashboard>
  <metrics>关键指标卡片</metrics>
  <charts>可视化图表</charts>
  <tables>详细数据表格</tables>
  <filters>交互式筛选器</filters>
</dashboard>
```

### 3. 简报格式
```text
【微信数据分析简报】
日期：YYYY-MM-DD
范围：[数据范围]

▶ 核心发现：
  • 发现1：XXX
  • 发现2：XXX
  
▶ 数据指标：
  • 指标1：数值
  • 指标2：数值

▶ 行动建议：
  1. 建议1
  2. 建议2
```

## 自定义脚本示例

### 示例1：特定人员活跃度分析
```python
# 分析特定人员在不同群组的活跃度
targets = ["张三", "李四", "王五"]
groups = await get_all_groups()

for person in targets:
    activity = {}
    for group in groups:
        messages = await get_messages(group=group, sender=person, days=30)
        activity[group] = {
            "count": len(messages),
            "avg_length": avg([len(m.content) for m in messages]),
            "peak_hours": analyze_peak_hours(messages)
        }
    
    generate_person_report(person, activity)
```

### 示例2：关键词预警系统
```python
# 设置关键词预警
alert_keywords = ["紧急", "故障", "投诉", "延期", "事故"]
alert_threshold = 3

messages = await get_recent_messages(hours=24)
alerts = []

for keyword in alert_keywords:
    matches = filter_messages(messages, keyword)
    if len(matches) >= alert_threshold:
        alerts.append({
            "keyword": keyword,
            "count": len(matches),
            "samples": matches[:5],
            "groups": get_unique_groups(matches)
        })

if alerts:
    send_alert_notification(alerts)
```

## 使用建议

1. **明确分析目标**: 在开始前清晰定义要解决的问题
2. **选择合适的时间范围**: 根据分析目标选择合适的数据时间窗口
3. **注意数据隐私**: 确保分析结果的使用符合隐私政策
4. **迭代优化**: 根据初步结果调整参数，进行深入分析
5. **结合上下文**: 分析结果需要结合实际业务场景解读

## 执行命令

请根据您的具体需求，选择或组合以上分析选项，我将为您执行定制化的微信聊天数据分析。

如需要特殊的分析需求，请直接说明，我会为您设计专门的分析方案。