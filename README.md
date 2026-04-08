# 急诊抢救室多维度资源联动仿真系统

## 项目简介

基于离散事件仿真（DES）的急诊抢救室多维度资源联动仿真系统。读取/生成急诊抢救室各环节时间数据（分诊、候诊、处置、检查、转运），并行构建患者流转、护士工作量、设备占用三维度甘特图，自动输出瓶颈分析报告和多方案比对。为急诊护士长/门诊办提供「调配置能省多少时间」的量化依据。

## 核心功能

- **数据加载**：支持模拟数据生成（基于 Faker 脱敏）和真实数据导入（Excel/CSV）
- **SimPy 仿真引擎**：离散事件仿真患者流转全流程
- **多维度甘特图**：患者流转、护士工作量、设备占用三维度并行可视化
- **瓶颈分析**：自动识别各环节等待时间和瓶颈资源
- **多方案比对**：支持多个配置方案对比分析
- **Streamlit 仪表盘**：Web 界面交互式分析
- **CLI 工具**：命令行批量查询和报告生成

## 技术栈

- Python 3.10+
- SimPy（离散事件仿真）
- Plotly（甘特图可视化）
- Streamlit（Web 仪表盘）
- Click（CLI 框架）
- Pandas/NumPy（数据处理）
- Faker（模拟数据生成）

## 快速开始

### 安装依赖

```bash
pip install -r requirements.txt
```

### 运行仿真

```bash
# 使用默认配置运行仿真
python -m emergency_rescue_sim simulate --patients 50

# 使用 YAML 配置文件
python -m emergency_rescue_sim simulate --config data/default_config.yaml

# 生成甘特图
python -m emergency_rescue_sim gantt --type multi

# 运行瓶颈分析
python -m emergency_rescue_sim analyze

# 生成完整报告
python -m emergency_rescue_sim report
```

### 启动 Web 仪表盘

```bash
streamlit run src/emergency_rescue_sim/dashboard.py
```

## 项目结构

```
emergency-rescue-sim/
├── README.md
├── requirements.txt
├── buymeacoffee.png
├── .gitignore
├── data/                    # 示例数据和配置
├── src/emergency_rescue_sim/
│   ├── __init__.py
│   ├── __main__.py
│   ├── config.py           # 配置管理
│   ├── models.py           # 数据模型
│   ├── data_loader.py      # 数据加载/生成
│   ├── engine.py           # SimPy 仿真引擎
│   ├── reports.py          # 甘特图和报告生成
│   ├── cli.py              # CLI 命令
│   └── dashboard.py        # Streamlit 仪表盘
└── tests/                   # 单元测试
```

## 使用示例

### CLI 仿真

```bash
# 基础仿真
python -m emergency_rescue_sim simulate --beds 5 --nurses 8 --patients 100

# 多方案比对
python -m emergency_rescue_sim compare --scenario-file data/sample_scenarios.yaml
```

### 示例数据

项目提供了示例数据和预配置方案，可直接用于演示和测试：

#### 示例患者数据

`data/sample_patients.csv` 包含 50 条模拟患者记录，字段包括：
- `patient_id`: 患者ID
- `arrival_time`: 到达时间
- `triage_time`: 分诊时间（分钟）
- `treatment_time`: 处置时间（分钟）
- `examination_time`: 检查时间（分钟）
- `transfer_time`: 转运时间（分钟）
- `priority`: 优先级（1=危重，2=急症，3=常规，4=轻症）

#### 重新生成示例数据

```bash
cd data
python generate_sample_data.py --n-patients 100 --seed 123
```

参数说明：
- `--n-patients / -n`: 患者数量（默认 50）
- `--seed / -s`: 随机种子（默认 42）
- `--arrival-rate / -a`: 平均到达间隔分钟数（默认 2.0）

#### 默认配置

`data/default_config.yaml` 包含标准资源配置：
- 床位数: 3
- 护士数: 5
- 设备: 心电监护仪4台、呼吸机2台、除颤仪2台、输液泵6台
- 仿真患者数: 50

#### 预定义比对方案

`data/sample_scenarios.yaml` 包含三个预定义方案：

| 方案 | 床位 | 护士 | 心电监护仪 | 呼吸机 | 除颤仪 | 输液泵 |
|------|------|------|-----------|--------|--------|--------|
| 保守方案 | 2 | 3 | 2 | 1 | 1 | 2 |
| 标准方案 | 3 | 5 | 4 | 2 | 2 | 6 |
| 扩充方案 | 5 | 8 | 6 | 3 | 3 | 10 |

使用比对方案：
```bash
python -m emergency_rescue_sim compare --scenario-file data/sample_scenarios.yaml --runs-per-scenario 3
```

### Python API

```python
from emergency_rescue_sim import EmergencySimulationEngine, load_config

# 加载配置
config = load_config('data/default_config.yaml')

# 运行仿真
engine = EmergencySimulationEngine(config)
result = engine.run_simulation(n_patients=50)

# 获取结果
print(f"平均停留时间: {result.get_avg_stay_time()}")
print(f"瓶颈环节: {result.get_bottleneck()}")
```

## 开发

### 运行测试

```bash
pytest tests/ -v
```

### 代码 lint

```bash
ruff check src/
```

## License

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
