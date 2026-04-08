"""
命令行接口模块
提供 CLI 命令用于运行仿真、生成报告和导出数据
"""

import os
import json
import yaml
import click
from pathlib import Path
from typing import Optional, Dict, Any

from .config import (
    SimulationConfig,
    ResourceConfig,
    ProcessTimeConfig,
    ArrivalConfig,
    load_config,
    get_default_config
)
from .engine import run_simulation
from .reports import (
    GanttChartGenerator,
    BottleneckAnalyzer,
    MultiScenarioComparator,
    ExportManager
)
from .models import SimulationResult


@click.group()
@click.version_option(version="1.0.0")
def cli():
    """
    急诊抢救室多维度资源联动仿真系统

    基于离散事件仿真的急诊抢救室资源分析工具
    """
    pass


@cli.command('simulate')
@click.option('--beds', type=int, default=None, help='抢救室床位数')
@click.option('--nurses', type=int, default=None, help='护士人数')
@click.option('--equipment', type=str, default=None, help='设备配置，格式：心电监护仪:4,呼吸机:2,除颤仪:2,输液泵:6')
@click.option('--patients', type=int, default=None, help='仿真患者数量')
@click.option('--seed', type=int, default=None, help='随机种子')
@click.option('--output-dir', type=click.Path(), default='output', help='输出目录路径')
@click.option('--config-file', type=click.Path(exists=True), default=None, help='YAML配置文件路径')
def simulate(beds, nurses, equipment, patients, seed, output_dir, config_file):
    """
    运行急诊抢救室仿真

    示例：
        emergency-rescue-sim simulate --beds 5 --nurses 8 --patients 100
        emergency-rescue-sim simulate --config-file config/default.yaml
        emergency-rescue-sim simulate --equipment "心电监护仪:6,呼吸机:3" --seed 123
    """
    # 加载配置
    if config_file:
        config = load_config(config_file)
        click.echo(f"从配置文件加载: {config_file}")
    else:
        config = get_default_config()

    # 命令行参数覆盖配置文件
    if beds is not None:
        config.resources.num_beds = beds
    if nurses is not None:
        config.resources.num_nurses = nurses
    if equipment is not None:
        config.resources.num_equipment = _parse_equipment(equipment)
    if patients is not None:
        config.n_patients = patients
    if seed is not None:
        config.random_seed = seed

    # 创建输出目录
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    click.echo("=" * 50)
    click.echo("急诊抢救室仿真系统")
    click.echo("=" * 50)
    click.echo(f"床位数: {config.resources.num_beds}")
    click.echo(f"护士数: {config.resources.num_nurses}")
    click.echo(f"设备配置: {config.resources.num_equipment}")
    click.echo(f"患者数: {config.n_patients}")
    click.echo(f"随机种子: {config.random_seed}")
    click.echo("=" * 50)

    # 运行仿真
    click.echo("正在运行仿真...")
    result = run_simulation(config)

    # 保存结果
    result_file = output_path / "result.json"
    _save_result_json(result, result_file)
    click.echo(f"仿真结果已保存: {result_file}")

    # 生成甘特图
    click.echo("正在生成甘特图...")
    gantt_gen = GanttChartGenerator()
    gantt_html = output_path / "patient_gantt.html"
    gantt_gen.generate_patient_gantt(result, str(gantt_html))
    click.echo(f"患者甘特图已保存: {gantt_html}")

    # 生成多维度甘特图
    multi_gantt_html = output_path / "multi_dimensional_gantt.html"
    gantt_gen.generate_multi_dimensional_gantt(result, str(multi_gantt_html))
    click.echo(f"多维度甘特图已保存: {multi_gantt_html}")

    # 瓶颈分析
    click.echo("正在分析瓶颈...")
    bottleneck_analyzer = BottleneckAnalyzer()
    bottleneck_report = output_path / "bottleneck_report.md"
    bottleneck_analyzer.generate_bottleneck_report(result, str(bottleneck_report))
    click.echo(f"瓶颈分析报告已保存: {bottleneck_report}")

    # 资源利用率图
    util_html = output_path / "resource_utilization.html"
    gantt_gen.generate_resource_utilization_chart(result, str(util_html))
    click.echo(f"资源利用率图已保存: {util_html}")

    click.echo("=" * 50)
    click.echo(f"仿真完成！所有结果保存在: {output_path}")
    click.echo("=" * 50)


def _parse_equipment(equipment_str: str) -> Dict[str, int]:
    """
    解析设备配置字符串

    Args:
        equipment_str: 设备配置字符串，格式："心电监护仪:4,呼吸机:2,除颤仪:2,输液泵:6"

    Returns:
        设备配置字典
    """
    equipment = {}
    if not equipment_str:
        return equipment

    for item in equipment_str.split(','):
        if ':' in item:
            key, value = item.split(':', 1)
            equipment[key.strip()] = int(value.strip())
        else:
            # 默认数量为1
            equipment[item.strip()] = 1

    return equipment


def _save_result_json(result, output_path: Path) -> None:
    """
    将仿真结果保存为 JSON 文件

    Args:
        result: SimulationResult 对象
        output_path: 输出文件路径
    """
    data = {
        'sim_params': result.sim_params,
        'patient_events': [
            {
                'patient_id': e.patient_id,
                'event_type': e.event_type,
                'start_time': e.start_time,
                'end_time': e.end_time,
                'resource_id': e.resource_id,
                'priority': e.priority
            }
            for e in result.patient_events
        ],
        'nurse_tasks': [
            {
                'nurse_id': t.nurse_id,
                'task_type': t.task_type,
                'patient_id': t.patient_id,
                'start_time': t.start_time,
                'end_time': t.end_time,
                'priority': t.priority
            }
            for t in result.nurse_tasks
        ],
        'equipment_usages': [
            {
                'equipment_id': u.equipment_id,
                'equipment_type': u.equipment_type,
                'patient_id': u.patient_id,
                'start_time': u.start_time,
                'end_time': u.end_time
            }
            for u in result.equipment_usages
        ]
    }

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


@cli.command('analyze')
@click.option('--result-dir', type=click.Path(exists=True), required=True, help='仿真结果目录路径')
@click.option('--output', type=click.Path(), default=None, help='报告输出路径')
@click.option('--format', 'output_format', type=click.Choice(['text', 'json', 'markdown']), default='markdown', help='输出格式')
@click.option('--utilization-threshold', type=float, default=0.8, help='瓶颈识别利用率阈值')
def analyze(result_dir, output, output_format, utilization_threshold):
    """
    从仿真结果目录读取数据并生成瓶颈分析报告

    示例：
        emergency-rescue-sim analyze --result-dir output/test_run
        emergency-rescue-sim analyze --result-dir output/test_run --format json --output bottleneck.json
        emergency-rescue-sim analyze --result-dir output/test_run --utilization-threshold 0.75
    """
    result_path = Path(result_dir)

    # 读取仿真结果
    result_file = result_path / "result.json"
    if not result_file.exists():
        click.echo(f"错误: 未找到仿真结果文件 {result_file}", err=True)
        return

    click.echo(f"正在读取仿真结果: {result_file}")
    result = _load_result_json(result_file)

    # 创建瓶颈分析器
    bottleneck_analyzer = BottleneckAnalyzer()

    # 计算瓶颈分析
    wait_times = bottleneck_analyzer.calculate_wait_times(result)
    bottleneck_resources_dict = bottleneck_analyzer.identify_bottleneck_resources(result, utilization_threshold)
    ranked_bottlenecks = bottleneck_analyzer.rank_bottlenecks(result)

    # 将瓶颈资源字典展平为列表
    bottleneck_resources = []
    for resource_type, resources in bottleneck_resources_dict.items():
        for r in resources:
            bottleneck_resources.append({
                'resource_id': r['resource_id'],
                'resource_type': resource_type,
                'utilization': r['utilization']
            })

    # 根据格式输出报告
    if output_format == 'json':
        report_data = _build_analyze_json_report(result, wait_times, bottleneck_resources, ranked_bottlenecks, utilization_threshold)
        output_path = Path(output) if output else result_path / "bottleneck_analysis.json"
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(report_data, f, ensure_ascii=False, indent=2)
        click.echo(f"瓶颈分析报告已保存: {output_path}")

    elif output_format == 'text':
        report_text = _build_analyze_text_report(result, wait_times, bottleneck_resources, ranked_bottlenecks, utilization_threshold)
        output_path = Path(output) if output else result_path / "bottleneck_analysis.txt"
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(report_text)
        click.echo(f"瓶颈分析报告已保存: {output_path}")
        click.echo(report_text)

    else:  # markdown
        bottleneck_report_path = Path(output) if output else result_path / "bottleneck_analysis_report.md"
        bottleneck_analyzer.generate_bottleneck_report(result, str(bottleneck_report_path))
        click.echo(f"瓶颈分析报告已保存: {bottleneck_report_path}")


def _load_result_json(result_file: Path):
    """
    从 JSON 文件加载仿真结果

    Args:
        result_file: 结果 JSON 文件路径

    Returns:
        SimulationResult 对象
    """
    from .models import PatientEvent, NurseTask, EquipmentUsage, SimulationResult, EventType, Priority

    with open(result_file, 'r', encoding='utf-8') as f:
        data = json.load(f)

    # 重建 PatientEvent 列表
    patient_events = [
        PatientEvent(
            patient_id=e['patient_id'],
            event_type=EventType(e['event_type']) if isinstance(e['event_type'], str) else e['event_type'],
            start_time=e['start_time'],
            end_time=e['end_time'],
            resource_id=e.get('resource_id'),
            priority=Priority(e['priority']) if isinstance(e['priority'], int) else e.get('priority', Priority.ROUTINE)
        )
        for e in data['patient_events']
    ]

    # 重建 NurseTask 列表
    nurse_tasks = [
        NurseTask(
            nurse_id=t['nurse_id'],
            task_type=t['task_type'],
            patient_id=t['patient_id'],
            start_time=t['start_time'],
            end_time=t['end_time'],
            priority=Priority(t['priority']) if isinstance(t['priority'], int) else t.get('priority', Priority.ROUTINE)
        )
        for t in data['nurse_tasks']
    ]

    # 重建 EquipmentUsage 列表
    equipment_usages = [
        EquipmentUsage(
            equipment_id=u['equipment_id'],
            equipment_type=u['equipment_type'],
            patient_id=u['patient_id'],
            start_time=u['start_time'],
            end_time=u['end_time']
        )
        for u in data['equipment_usages']
    ]

    return SimulationResult(
        patient_events=patient_events,
        nurse_tasks=nurse_tasks,
        equipment_usages=equipment_usages,
        sim_params=data['sim_params']
    )


def _build_analyze_json_report(result, wait_times, bottleneck_resources, ranked_bottlenecks, utilization_threshold):
    """
    构建 JSON 格式的瓶颈分析报告

    Args:
        result: SimulationResult 对象
        wait_times: 各环节等待时间统计
        bottleneck_resources: 瓶颈资源列表
        ranked_bottlenecks: 排序后的瓶颈环节
        utilization_threshold: 利用率阈值

    Returns:
        报告字典
    """
    # 获取资源利用率
    utilization = _calculate_avg_utilization(result)

    report = {
        'summary': {
            'total_patients': len(set(e.patient_id for e in result.patient_events)),
            'total_events': len(result.patient_events),
            'total_nurse_tasks': len(result.nurse_tasks),
            'total_equipment_usages': len(result.equipment_usages),
            'utilization_threshold': utilization_threshold
        },
        'wait_times': {
            stage: {
                'mean': round(vals['mean'], 2) if vals['mean'] else 0,
                'min': round(vals['min'], 2) if vals['min'] else 0,
                'max': round(vals['max'], 2) if vals['max'] else 0
            }
            for stage, vals in wait_times.items()
        },
        'resource_utilization': {
            'nurses': {k: round(v * 100, 2) for k, v in utilization.get('nurses', {}).items()},
            'equipment': {k: round(v * 100, 2) for k, v in utilization.get('equipment', {}).items()},
            'beds': {k: round(v * 100, 2) for k, v in utilization.get('beds', {}).items()}
        },
        'bottleneck_resources': [
            {
                'resource_id': r['resource_id'],
                'resource_type': r['resource_type'],
                'utilization': round(r['utilization'] * 100, 2)
            }
            for r in bottleneck_resources
        ],
        'ranked_bottlenecks': [
            {
                'stage': b['stage'],
                'mean_wait_time': round(b['mean_wait_time'], 2) if b['mean_wait_time'] else 0,
                'severity': b.get('severity', 'normal')
            }
            for b in ranked_bottlenecks
        ]
    }

    return report


def _calculate_avg_utilization(result):
    """
    从仿真结果计算各资源平均利用率

    Args:
        result: SimulationResult 对象

    Returns:
        dict: 包含 nurses, equipment, beds 平均利用率的字典
    """
    if not result.patient_events:
        return {'nurses': {}, 'equipment': {}, 'beds': {}}

    # 计算总仿真时间
    all_times = []
    for e in result.patient_events:
        all_times.extend([e.start_time, e.end_time])
    for t in result.nurse_tasks:
        all_times.extend([t.start_time, t.end_time])
    for u in result.equipment_usages:
        all_times.extend([u.start_time, u.end_time])

    if not all_times:
        return {'nurses': {}, 'equipment': {}, 'beds': {}}

    total_time = max(all_times) - min(all_times)
    if total_time <= 0:
        return {'nurses': {}, 'equipment': {}, 'beds': {}}

    # 计算护士利用率
    nurse_busy_time = {}
    for task in result.nurse_tasks:
        duration = task.end_time - task.start_time
        nurse_busy_time[task.nurse_id] = nurse_busy_time.get(task.nurse_id, 0) + duration

    nurse_util = {}
    for nurse_id, busy_time in nurse_busy_time.items():
        nurse_util[nurse_id] = busy_time / total_time

    # 计算设备利用率
    equip_busy_time = {}
    for usage in result.equipment_usages:
        duration = usage.end_time - usage.start_time
        equip_busy_time[usage.equipment_id] = equip_busy_time.get(usage.equipment_id, 0) + duration

    equip_util = {}
    for equip_id, busy_time in equip_busy_time.items():
        equip_util[equip_id] = busy_time / total_time

    # 计算床位利用率（通过处置事件估算）
    bed_busy_time = {}
    for event in result.patient_events:
        if event.event_type == 'treatment' or event.event_type == 'examination':
            duration = event.end_time - event.start_time
            bed_id = event.resource_id or 'bed'
            bed_busy_time[bed_id] = bed_busy_time.get(bed_id, 0) + duration

    bed_util = {}
    for bed_id, busy_time in bed_busy_time.items():
        bed_util[bed_id] = busy_time / total_time

    return {'nurses': nurse_util, 'equipment': equip_util, 'beds': bed_util}


def _build_analyze_text_report(result, wait_times, bottleneck_resources, ranked_bottlenecks, utilization_threshold):
    """
    构建纯文本格式的瓶颈分析报告

    Args:
        result: SimulationResult 对象
        wait_times: 各环节等待时间统计
        bottleneck_resources: 瓶颈资源列表
        ranked_bottlenecks: 排序后的瓶颈环节
        utilization_threshold: 利用率阈值

    Returns:
        报告文本字符串
    """
    utilization = _calculate_avg_utilization(result)

    lines = []
    lines.append("=" * 60)
    lines.append("急诊抢救室瓶颈分析报告")
    lines.append("=" * 60)
    lines.append("")

    # 摘要
    total_patients = len(set(e.patient_id for e in result.patient_events))
    lines.append(f"【摘要】")
    lines.append(f"  总患者数: {total_patients}")
    lines.append(f"  总事件数: {len(result.patient_events)}")
    lines.append(f"  护士任务数: {len(result.nurse_tasks)}")
    lines.append(f"  设备使用次数: {len(result.equipment_usages)}")
    lines.append(f"  瓶颈识别阈值: {utilization_threshold * 100:.0f}%")
    lines.append("")

    # 各环节等待时间
    lines.append("【各环节平均等待时间】")
    stage_names = {
        'triage': '分诊',
        'treatment': '处置',
        'examination': '检查',
        'transfer': '转运',
        'total': '总停留'
    }
    for stage, vals in wait_times.items():
        stage_name = stage_names.get(stage, stage)
        mean = vals.get('mean', 0) or 0
        lines.append(f"  {stage_name}: {mean:.2f} 分钟")
    lines.append("")

    # 资源利用率
    lines.append("【资源平均利用率】")
    if utilization.get('nurses'):
        avg_nurse = sum(utilization['nurses'].values()) / len(utilization['nurses'])
        lines.append(f"  护士平均利用率: {avg_nurse * 100:.2f}%")
    if utilization.get('equipment'):
        avg_equip = sum(utilization['equipment'].values()) / len(utilization['equipment'])
        lines.append(f"  设备平均利用率: {avg_equip * 100:.2f}%")
    if utilization.get('beds'):
        avg_beds = sum(utilization['beds'].values()) / len(utilization['beds'])
        lines.append(f"  床位平均利用率: {avg_beds * 100:.2f}%")
    lines.append("")

    # 瓶颈资源
    if bottleneck_resources:
        lines.append(f"【瓶颈资源 (利用率 >= {utilization_threshold * 100:.0f}%)】")
        for r in bottleneck_resources:
            lines.append(f"  {r['resource_id']} ({r['resource_type']}): {r['utilization'] * 100:.2f}%")
    else:
        lines.append("【瓶颈资源】: 未发现瓶颈资源")
    lines.append("")

    # 瓶颈环节排序
    if ranked_bottlenecks:
        lines.append("【瓶颈环节排序】")
        for i, b in enumerate(ranked_bottlenecks, 1):
            stage_name = stage_names.get(b['stage'], b['stage'])
            severity = b.get('severity', 'normal')
            mean_time = b.get('mean_wait_time', 0) or 0
            lines.append(f"  {i}. {stage_name}: {mean_time:.2f} 分钟 (严重程度: {severity})")
    lines.append("")
    lines.append("=" * 60)

    return "\n".join(lines)


@cli.command('compare')
@click.option('--scenario-file', type=click.Path(exists=True), required=True, help='方案配置文件路径 (YAML格式)')
@click.option('--runs-per-scenario', type=int, default=3, help='每个方案运行次数 (默认: 3)')
@click.option('--output-dir', type=click.Path(), default='output/compare', help='输出目录路径 (默认: output/compare)')
@click.option('--base-config', type=click.Path(exists=True), default=None, help='基础配置文件路径 (可选，将被 scenario-file 中的 base_config 覆盖)')
def compare(scenario_file, runs_per_scenario, output_dir, base_config):
    """
    运行多方案比对分析

    从 YAML 配置文件读取多个方案配置，运行仿真并比对各方案的关键指标，
    生成比对报告、甘特图和推荐方案。

    示例：
        emergency-rescue-sim compare --scenario-file data/sample_scenarios.yaml
        emergency-rescue-sim compare --scenario-file scenarios.yaml --runs-per-scenario 5
        emergency-rescue-sim compare --scenario-file scenarios.yaml --output-dir output/my_compare
    """
    import yaml

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    click.echo("=" * 60)
    click.echo("急诊抢救室多方案比对分析")
    click.echo("=" * 60)

    # 加载方案配置文件
    click.echo(f"正在加载方案配置: {scenario_file}")
    with open(scenario_file, 'r', encoding='utf-8') as f:
        scenario_data = yaml.safe_load(f)

    # 获取基础配置
    if base_config:
        config = load_config(base_config)
        click.echo(f"从基础配置加载: {base_config}")
    elif scenario_data.get('base_config'):
        base_config_path = scenario_data['base_config']
        config = load_config(base_config_path)
        click.echo(f"从方案配置文件中的 base_config 加载: {base_config_path}")
    else:
        config = get_default_config()
        click.echo("使用默认基础配置")

    # 获取方案列表
    scenarios = scenario_data.get('scenarios', [])
    if not scenarios:
        click.echo("错误: 方案配置文件中未找到 scenarios 列表", err=True)
        return

    click.echo(f"找到 {len(scenarios)} 个方案")
    click.echo(f"每个方案运行 {runs_per_scenario} 次")
    click.echo(f"输出目录: {output_path}")
    click.echo("=" * 60)

    # 创建比对器
    comparator = MultiScenarioComparator()

    # 运行多方案仿真（带进度显示）
    click.echo("\n开始多方案仿真...")
    all_results = []

    total_runs = len(scenarios) * runs_per_scenario
    current_run = 0

    with click.progressbar(
        length=total_runs,
        label='仿真进度',
        show_eta=True
    ) as bar:
        for scenario in scenarios:
            scenario_name = scenario.get('name', f'方案{len(all_results)+1}')
            scenario_results = []

            # 创建该方案的配置
            scenario_config = comparator._create_scenario_config(config, scenario)

            for run_idx in range(runs_per_scenario):
                current_run += 1
                bar.update(1)

                # 每个运行使用不同种子
                seed = scenario.get('random_seed', 42) + run_idx
                result = run_simulation(scenario_config, seed=seed)
                scenario_results.append(result)

            # 计算该方案的汇总统计
            summary = comparator._summarize_scenario_results(scenario_name, scenario_results, scenario)
            all_results.append({
                'scenario_name': scenario_name,
                'scenario_config': scenario,
                'results': scenario_results,
                'summary': summary
            })

            click.echo(f"\n  方案 '{scenario_name}' 完成: {runs_per_scenario} 次运行")

    click.echo("\n" + "=" * 60)
    click.echo("正在生成比对报告...")

    # 生成比对表格
    comparison_table_path = output_path / "comparison_table.csv"
    df = comparator.generate_comparison_table(all_results, str(comparison_table_path))
    click.echo(f"比对表格已保存: {comparison_table_path}")

    # 生成比对图表
    comparison_chart_path = output_path / "comparison_chart.html"
    fig = comparator.generate_comparison_chart(all_results, str(comparison_chart_path))
    click.echo(f"比对图表已保存: {comparison_chart_path}")

    # 保存完整比对报告
    comparison_report_path = output_path / "comparison_report.md"
    report_content = comparator.save_comparison_report(all_results, str(comparison_report_path))
    click.echo(f"比对报告已保存: {comparison_report_path}")

    # 输出推荐方案
    recommendation = comparator.recommend_best_scenario(all_results)
    if recommendation.get('recommended'):
        click.echo("\n" + "=" * 60)
        click.echo(f"【推荐方案】: {recommendation['recommended']}")
        rec_score = recommendation.get('recommended_score', {})
        click.echo(f"综合得分: {rec_score.get('total_score', 0):.2f} / 100")
        click.echo(f"  - 等待时间得分: {rec_score.get('wait_time_score', 0):.2f}")
        click.echo(f"  - 护士利用率得分: {rec_score.get('nurse_util_score', 0):.2f}")
        click.echo(f"  - 设备利用率得分: {rec_score.get('equipment_util_score', 0):.2f}")
        click.echo(f"  - 床位利用率得分: {rec_score.get('bed_util_score', 0):.2f}")
        click.echo(f"  - 总停留时间得分: {rec_score.get('total_stay_score', 0):.2f}")

        raw = rec_score.get('raw_metrics', {})
        click.echo(f"\n原始指标:")
        click.echo(f"  - 平均等待时间: {raw.get('wait_time', 0):.2f} 分钟")
        click.echo(f"  - 护士利用率: {raw.get('nurse_util', 0):.1f}%")
        click.echo(f"  - 设备利用率: {raw.get('equipment_util', 0):.1f}%")
        click.echo(f"  - 床位利用率: {raw.get('bed_util', 0):.1f}%")
        click.echo(f"  - 总停留时间: {raw.get('total_stay', 0):.2f} 分钟")

    # 打印比对表格
    click.echo("\n" + "=" * 60)
    click.echo("【各方案关键指标对比】")
    click.echo("=" * 60)
    print(df.to_string(index=False))

    click.echo("\n" + "=" * 60)
    click.echo(f"多方案比对完成！所有结果保存在: {output_path}")
    click.echo("=" * 60)


@cli.command('gantt')
@click.option('--result-dir', type=click.Path(exists=True), required=True, help='仿真结果目录路径')
@click.option('--output-dir', type=click.Path(), default=None, help='输出目录路径（默认与result-dir相同）')
@click.option('--type', 'gantt_type', type=click.Choice(['patient', 'nurse', 'equipment', 'multi', 'utilization']), default='multi', help='甘特图类型：patient-患者时间线, nurse-护士任务, equipment-设备使用, multi-三维度叠加, utilization-资源利用率')
@click.option('--format', 'output_format', type=click.Choice(['html', 'png', 'both']), default='html', help='输出格式：html-交互式HTML, png-静态图片, both-同时输出两种格式')
def gantt(result_dir, output_dir, gantt_type, output_format):
    """
    从仿真结果生成甘特图

    示例：
        emergency-rescue-sim gantt --result-dir output/test_run
        emergency-rescue-sim gantt --result-dir output/test_run --type patient --format both
        emergency-rescue-sim gantt --result-dir output/test_run --type multi --output-dir output/gantts
    """
    result_path = Path(result_dir)
    output_path = Path(output_dir) if output_dir else result_path

    # 读取仿真结果
    result_file = result_path / "result.json"
    if not result_file.exists():
        click.echo(f"错误: 未找到仿真结果文件 {result_file}", err=True)
        return

    click.echo(f"正在读取仿真结果: {result_file}")
    result = _load_result_json(result_file)

    # 创建甘特图生成器
    gantt_gen = GanttChartGenerator()

    # 确保输出目录存在
    output_path.mkdir(parents=True, exist_ok=True)

    click.echo(f"正在生成甘特图 (类型: {gantt_type}, 格式: {output_format})...")

    # 根据类型生成甘特图
    if gantt_type == 'patient':
        filename_prefix = 'patient_gantt'
        fig = gantt_gen.generate_patient_gantt(result)

    elif gantt_type == 'nurse':
        filename_prefix = 'nurse_gantt'
        # 生成护士专用甘特图（复用多维度中的护士子图逻辑）
        fig = _generate_nurse_only_gantt(result)

    elif gantt_type == 'equipment':
        filename_prefix = 'equipment_gantt'
        # 生成设备专用甘特图
        fig = _generate_equipment_only_gantt(result)

    elif gantt_type == 'multi':
        filename_prefix = 'multi_dimensional_gantt'
        fig = gantt_gen.generate_multi_dimensional_gantt(result)

    elif gantt_type == 'utilization':
        filename_prefix = 'resource_utilization'
        fig = gantt_gen.generate_resource_utilization_chart(result)

    else:
        click.echo(f"错误: 不支持的甘特图类型 {gantt_type}", err=True)
        return

    # 保存图表
    saved_files = []
    if output_format in ('html', 'both'):
        html_path = output_path / f"{filename_prefix}.html"
        gantt_gen.save_html(fig, str(html_path))
        saved_files.append(str(html_path))
        click.echo(f"HTML 已保存: {html_path}")

    if output_format in ('png', 'both'):
        png_path = output_path / f"{filename_prefix}.png"
        gantt_gen.save_png(fig, str(png_path))
        saved_files.append(str(png_path))
        click.echo(f"PNG 已保存: {png_path}")

    click.echo(f"甘特图生成完成！共保存 {len(saved_files)} 个文件到: {output_path}")


def _generate_nurse_only_gantt(result: SimulationResult):
    """
    生成护士专用甘特图

    Args:
        result: 仿真结果对象

    Returns:
        Plotly Figure 对象
    """
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots

    nurse_colors = {
        '分诊': '#2196F3',
        '处置': '#FF9800',
        '护理': '#4CAF50',
        '转运': '#00BCD4',
        '其他': '#9E9E9E'
    }

    fig = make_subplots(
        rows=1, cols=1,
        subplot_titles=('护士工作量甘特图',)
    )

    nurse_tasks = sorted(
        result.nurse_tasks,
        key=lambda t: (t.nurse_id, t.start_time)
    )
    nurse_ids = sorted(set(t.nurse_id for t in nurse_tasks))

    for nurse_id in nurse_ids:
        tasks = [t for t in nurse_tasks if t.nurse_id == nurse_id]
        for task in tasks:
            color = nurse_colors.get(task.task_type, '#9E9E9E')
            fig.add_trace(go.Bar(
                x=[task.duration],
                y=[f"{nurse_id}"],
                base=task.start_time,
                orientation='h',
                marker_color=color,
                text=f"{task.task_type}<br>P{task.patient_id}<br>{task.duration:.1f}min",
                hoverinfo='text',
                name=task.task_type,
                showlegend=True
            ))

    # 计算时间范围
    if nurse_tasks:
        min_time = min(t.start_time for t in nurse_tasks)
        max_time = max(t.end_time for t in nurse_tasks)
    else:
        min_time, max_time = 0, 100

    fig.update_layout(
        title={
            'text': '护士工作量甘特图',
            'font': {'size': 18}
        },
        xaxis_title='时间（分钟）',
        yaxis_title='护士ID',
        xaxis=dict(
            range=[min_time, max(max_time * 1.1, min_time + 10)],
            tickfont={'size': 10}
        ),
        yaxis=dict(
            categoryorder='total ascending',
            tickfont={'size': 10}
        ),
        legend=dict(
            title='任务类型',
            yanchor='top',
            y=0.99,
            xanchor='left',
            x=1.02
        ),
        barmode='overlay',
        height=max(400, len(nurse_ids) * 30 + 150),
        margin=dict(r=150)
    )

    return fig


def _generate_equipment_only_gantt(result: SimulationResult):
    """
    生成设备专用甘特图

    Args:
        result: 仿真结果对象

    Returns:
        Plotly Figure 对象
    """
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots

    equipment_colors = {
        '心电监护仪': '#E91E63',
        '呼吸机': '#9C27B0',
        '除颤仪': '#673AB7',
        '输液泵': '#3F51B5',
        '其他': '#9E9E9E'
    }

    fig = make_subplots(
        rows=1, cols=1,
        subplot_titles=('设备使用甘特图',)
    )

    equipment_usages = sorted(
        result.equipment_usages,
        key=lambda u: (u.equipment_id, u.start_time)
    )
    equipment_ids = sorted(set(u.equipment_id for u in equipment_usages))

    for equipment_id in equipment_ids:
        usages = [u for u in equipment_usages if u.equipment_id == equipment_id]
        for usage in usages:
            color = equipment_colors.get(usage.equipment_type, '#9E9E9E')
            fig.add_trace(go.Bar(
                x=[usage.duration],
                y=[f"{equipment_id}"],
                base=usage.start_time,
                orientation='h',
                marker_color=color,
                text=f"{usage.equipment_type}<br>P{usage.patient_id}<br>{usage.duration:.1f}min",
                hoverinfo='text',
                name=usage.equipment_type,
                showlegend=True
            ))

    # 计算时间范围
    if equipment_usages:
        min_time = min(u.start_time for u in equipment_usages)
        max_time = max(u.end_time for u in equipment_usages)
    else:
        min_time, max_time = 0, 100

    fig.update_layout(
        title={
            'text': '设备使用甘特图',
            'font': {'size': 18}
        },
        xaxis_title='时间（分钟）',
        yaxis_title='设备ID',
        xaxis=dict(
            range=[min_time, max(max_time * 1.1, min_time + 10)],
            tickfont={'size': 10}
        ),
        yaxis=dict(
            categoryorder='total ascending',
            tickfont={'size': 10}
        ),
        legend=dict(
            title='设备类型',
            yanchor='top',
            y=0.99,
            xanchor='left',
            x=1.02
        ),
        barmode='overlay',
        height=max(400, len(equipment_ids) * 30 + 150),
        margin=dict(r=150)
    )

    return fig


@cli.command('report')
@click.option('--config', 'config_file', type=click.Path(exists=True), default=None, help='配置文件路径 (YAML格式)')
@click.option('--output-dir', type=click.Path(), default='output/report', help='输出目录路径 (默认: output/report)')
@click.option('--include-gantt/--no-gantt', default=True, help='是否生成甘特图 (默认: True)')
@click.option('--include-comparison/--no-comparison', default=False, help='是否运行多方案比对 (默认: False)')
@click.option('--scenario-file', type=click.Path(exists=True), default=None, help='方案配置文件路径 (YAML格式, 当 --include-comparison 时必填)')
@click.option('--runs-per-scenario', type=int, default=3, help='每个方案运行次数 (默认: 3, 当 --include-comparison 时有效)')
@click.option('--beds', type=int, default=None, help='抢救室床位数 (覆盖配置文件)')
@click.option('--nurses', type=int, default=None, help='护士人数 (覆盖配置文件)')
@click.option('--equipment', type=str, default=None, help='设备配置 (覆盖配置文件)')
@click.option('--patients', type=int, default=None, help='仿真患者数量 (覆盖配置文件)')
@click.option('--seed', type=int, default=None, help='随机种子')
def report(config_file, output_dir, include_gantt, include_comparison, scenario_file, runs_per_scenario, beds, nurses, equipment, patients, seed):
    """
    生成完整分析报告（一次性完成仿真、甘特图、瓶颈分析）

    该命令综合了 simulate、analyze 和可选的 compare 功能，
    为急诊抢救室生成完整的资源联动分析报告。

    示例：
        emergency-rescue-sim report --config data/default_config.yaml
        emergency-rescue-sim report --output-dir output/my_report --include-gantt
        emergency-rescue-sim report --include-comparison --scenario-file data/sample_scenarios.yaml
    """
    import yaml

    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    click.echo("=" * 60)
    click.echo("急诊抢救室完整分析报告生成")
    click.echo("=" * 60)

    # ========== 第1步：运行仿真 ==========
    click.echo("\n【第1步】运行仿真...")

    # 加载配置
    if config_file:
        config = load_config(config_file)
        click.echo(f"  从配置文件加载: {config_file}")
    else:
        config = get_default_config()
        click.echo(f"  使用默认配置")

    # 命令行参数覆盖配置文件
    if beds is not None:
        config.resources.num_beds = beds
        click.echo(f"  床位数覆盖: {beds}")
    if nurses is not None:
        config.resources.num_nurses = nurses
        click.echo(f"  护士数覆盖: {nurses}")
    if equipment is not None:
        config.resources.num_equipment = _parse_equipment(equipment)
        click.echo(f"  设备配置覆盖: {equipment}")
    if patients is not None:
        config.n_patients = patients
        click.echo(f"  患者数覆盖: {patients}")
    if seed is not None:
        config.random_seed = seed
        click.echo(f"  随机种子覆盖: {seed}")

    click.echo(f"\n  仿真配置:")
    click.echo(f"    床位数: {config.resources.num_beds}")
    click.echo(f"    护士数: {config.resources.num_nurses}")
    click.echo(f"    设备: {config.resources.num_equipment}")
    click.echo(f"    患者数: {config.n_patients}")
    click.echo(f"    随机种子: {config.random_seed}")

    # 运行仿真
    result = run_simulation(config)
    click.echo(f"  仿真完成! 生成 {len(result.patient_events)} 个事件")

    # 保存仿真结果
    result_file = output_path / "result.json"
    _save_result_json(result, result_file)
    click.echo(f"  仿真结果已保存: {result_file}")

    # ========== 第2步：瓶颈分析 ==========
    click.echo("\n【第2步】瓶颈分析...")

    bottleneck_analyzer = BottleneckAnalyzer()

    # 计算瓶颈分析
    wait_times = bottleneck_analyzer.calculate_wait_times(result)
    bottleneck_resources = bottleneck_analyzer.identify_bottleneck_resources(result)
    ranked_bottlenecks = bottleneck_analyzer.rank_bottlenecks(result)

    # 生成瓶颈报告
    bottleneck_report_path = output_path / "bottleneck_report.md"
    bottleneck_analyzer.generate_bottleneck_report(result, str(bottleneck_report_path))
    click.echo(f"  瓶颈分析报告已保存: {bottleneck_report_path}")

    # 生成瓶颈分析摘要（纯文本）
    text_report_path = output_path / "bottleneck_summary.txt"
    utilization = _calculate_avg_utilization(result)
    text_content = _build_analyze_text_report(result, wait_times, _flatten_bottleneck_resources(bottleneck_resources), ranked_bottlenecks, 0.8)
    with open(text_report_path, 'w', encoding='utf-8') as f:
        f.write(text_content)
    click.echo(f"  瓶颈摘要已保存: {text_report_path}")

    # ========== 第3步：甘特图生成 ==========
    if include_gantt:
        click.echo("\n【第3步】生成甘特图...")

        gantt_gen = GanttChartGenerator()

        # 患者时间线甘特图
        patient_gantt_path = output_path / "patient_gantt.html"
        gantt_gen.generate_patient_gantt(result, str(patient_gantt_path))
        click.echo(f"  患者甘特图已保存: {patient_gantt_path}")

        # 多维度甘特图
        multi_gantt_path = output_path / "multi_dimensional_gantt.html"
        gantt_gen.generate_multi_dimensional_gantt(result, str(multi_gantt_path))
        click.echo(f"  多维度甘特图已保存: {multi_gantt_path}")

        # 资源利用率图
        util_path = output_path / "resource_utilization.html"
        gantt_gen.generate_resource_utilization_chart(result, str(util_path))
        click.echo(f"  资源利用率图已保存: {util_path}")

        # 护士专用甘特图
        nurse_gantt_path = output_path / "nurse_gantt.html"
        nurse_fig = _generate_nurse_only_gantt(result)
        gantt_gen.save_html(nurse_fig, str(nurse_gantt_path))
        click.echo(f"  护士甘特图已保存: {nurse_gantt_path}")

        # 设备专用甘特图
        equip_gantt_path = output_path / "equipment_gantt.html"
        equip_fig = _generate_equipment_only_gantt(result)
        gantt_gen.save_html(equip_fig, str(equip_gantt_path))
        click.echo(f"  设备甘特图已保存: {equip_gantt_path}")
    else:
        click.echo("\n【第3步】跳过甘特图生成 (--no-gantt)")

    # ========== 第4步：数据导出 ==========
    click.echo("\n【第4步】导出数据...")

    exporter = ExportManager()

    # 导出为 Excel
    excel_path = output_path / "simulation_data.xlsx"
    exporter.export_patient_events_to_excel(result, str(output_path / "patient_events.xlsx"))
    exporter.export_nurse_tasks_to_excel(result, str(output_path / "nurse_tasks.xlsx"))
    exporter.export_equipment_usage_to_excel(result, str(output_path / "equipment_usage.xlsx"))
    click.echo(f"  Excel 数据已保存到: {output_path}")

    # 导出为 CSV
    exporter.export_all_to_csv(result, str(output_path))
    click.echo(f"  CSV 数据已保存到: {output_path}")

    # 导出汇总统计为 JSON
    json_path = output_path / "summary.json"
    exporter.export_summary_to_json(result, str(json_path))
    click.echo(f"  汇总统计已保存: {json_path}")

    # ========== 第5步：多方案比对（可选） ==========
    if include_comparison:
        click.echo("\n【第5步】多方案比对...")

        if not scenario_file:
            click.echo("  错误: --include-comparison 需要 --scenario-file 参数", err=True)
            scenario_file = output_path.parent / "sample_scenarios.yaml"
            if scenario_file.exists():
                click.echo(f"  自动找到方案文件: {scenario_file}")
            else:
                click.echo("  跳过多方案比对 (未找到方案配置文件)")
                include_comparison = False
        else:
            click.echo(f"  方案配置文件: {scenario_file}")

        if include_comparison and scenario_file:
            # 运行多方案比对
            comparator = MultiScenarioComparator()

            with open(scenario_file, 'r', encoding='utf-8') as f:
                scenario_data = yaml.safe_load(f)

            # 获取基础配置
            if scenario_data.get('base_config'):
                base_config_path = scenario_data['base_config']
                base_config = load_config(base_config_path)
            else:
                base_config = config  # 使用当前配置

            scenarios = scenario_data.get('scenarios', [])
            if scenarios:
                compare_output_dir = output_path / "comparison"
                compare_output_dir.mkdir(parents=True, exist_ok=True)

                click.echo(f"  开始多方案比对 ({len(scenarios)} 个方案, 每个 {runs_per_scenario} 次)...")

                all_results = []
                total_runs = len(scenarios) * runs_per_scenario

                with click.progressbar(length=total_runs, label='  比对仿真进度', show_eta=True) as bar:
                    for scenario in scenarios:
                        scenario_name = scenario.get('name', f'方案{len(all_results)+1}')
                        scenario_results = []
                        scenario_config = comparator._create_scenario_config(base_config, scenario)

                        for run_idx in range(runs_per_scenario):
                            seed = scenario.get('random_seed', 42) + run_idx
                            result = run_simulation(scenario_config, seed=seed)
                            scenario_results.append(result)
                            bar.update(1)

                        summary = comparator._summarize_scenario_results(scenario_name, scenario_results, scenario)
                        all_results.append({
                            'scenario_name': scenario_name,
                            'scenario_config': scenario,
                            'results': scenario_results,
                            'summary': summary
                        })

                # 生成比对报告
                comparator.generate_comparison_table(all_results, str(compare_output_dir / "comparison_table.csv"))
                comparator.generate_comparison_chart(all_results, str(compare_output_dir / "comparison_chart.html"))
                comparator.save_comparison_report(all_results, str(compare_output_dir / "comparison_report.md"))

                # 推荐方案
                recommendation = comparator.recommend_best_scenario(all_results)
                if recommendation.get('recommended'):
                    click.echo(f"\n  【推荐方案】: {recommendation['recommended']}")

                click.echo(f"  比对结果已保存到: {compare_output_dir}")
            else:
                click.echo("  方案配置文件为空，跳过多方案比对")
    else:
        click.echo("\n【第5步】跳过多方案比对 (--no-comparison)")

    # ========== 生成报告目录说明 ==========
    readme_content = f"""# 仿真分析报告

本目录包含急诊抢救室多维度资源联动仿真的完整分析结果。

## 目录结构

- `result.json` - 仿真原始结果
- `bottleneck_report.md` - 瓶颈分析详细报告
- `bottleneck_summary.txt` - 瓶颈分析摘要
- `patient_gantt.html` - 患者流转时间线甘特图
- `multi_dimensional_gantt.html` - 多维度甘特图（患者+护士+设备）
- `nurse_gantt.html` - 护士工作量甘特图
- `equipment_gantt.html` - 设备使用甘特图
- `resource_utilization.html` - 资源利用率图
- `patient_events.xlsx` - 患者事件数据（Excel）
- `nurse_tasks.xlsx` - 护士任务数据（Excel）
- `equipment_usage.xlsx` - 设备使用数据（Excel）
- `summary.json` - 仿真汇总统计

## 生成参数

- 床位数: {config.resources.num_beds}
- 护士数: {config.resources.num_nurses}
- 设备配置: {config.resources.num_equipment}
- 患者数: {config.n_patients}
- 随机种子: {config.random_seed}

生成时间: {__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
"""

    readme_path = output_path / "README.md"
    with open(readme_path, 'w', encoding='utf-8') as f:
        f.write(readme_content)

    # ========== 完成 ==========
    click.echo("\n" + "=" * 60)
    click.echo("完整分析报告生成完成!")
    click.echo(f"所有结果保存在: {output_path}")
    click.echo("=" * 60)

    # 打印关键指标摘要
    click.echo("\n【关键指标摘要】")
    total_patients = len(set(e.patient_id for e in result.patient_events))
    click.echo(f"  总患者数: {total_patients}")
    for stage, vals in wait_times.items():
        if stage != 'total' and vals.get('mean'):
            click.echo(f"  {stage} 平均等待: {vals['mean']:.2f} 分钟")
    if ranked_bottlenecks:
        top_bottleneck = ranked_bottlenecks[0]
        click.echo(f"  主要瓶颈: {top_bottleneck['stage']} ({top_bottleneck.get('severity', 'normal')})")


def _flatten_bottleneck_resources(bottleneck_resources_dict):
    """将瓶颈资源字典展平为列表"""
    bottleneck_resources = []
    for resource_type, resources in bottleneck_resources_dict.items():
        for r in resources:
            bottleneck_resources.append({
                'resource_id': r['resource_id'],
                'resource_type': resource_type,
                'utilization': r['utilization']
            })
    return bottleneck_resources


def main():
    """CLI 主入口"""
    cli()


if __name__ == '__main__':
    main()