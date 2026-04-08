"""
甘特图和报告模块单元测试
测试甘特图生成、瓶颈分析、多方案比对、数据导出功能
"""

import sys
import os

# 添加 src 目录到 Python 路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

import pytest
import tempfile
import json
from emergency_rescue_sim.config import (
    SimulationConfig,
    ResourceConfig,
    ProcessTimeConfig,
    ArrivalConfig
)
from emergency_rescue_sim.engine import run_simulation
from emergency_rescue_sim.models import EventType
from emergency_rescue_sim.reports import (
    GanttChartGenerator,
    BottleneckAnalyzer,
    MultiScenarioComparator,
    ExportManager
)


@pytest.fixture
def sample_result():
    """生成示例仿真结果用于测试"""
    config = SimulationConfig(
        resources=ResourceConfig(
            num_beds=3,
            num_nurses=4,
            num_equipment={"心电监护仪": 2, "呼吸机": 1}
        ),
        process_times=ProcessTimeConfig(
            triage_time_mean=2.0,
            treatment_time_mean=5.0,
            examination_time_mean=3.0,
            transfer_time_mean=1.0
        ),
        arrival=ArrivalConfig(
            arrival_rate=3.0,
            priority_distribution={1: 0.0, 2: 0.0, 3: 1.0, 4: 0.0}
        ),
        n_patients=5,
        random_seed=42
    )
    result = run_simulation(config, n_patients=5, seed=42)
    return result


@pytest.fixture
def sample_result_dir(sample_result):
    """创建临时目录并保存示例仿真结果"""
    with tempfile.TemporaryDirectory() as tmpdir:
        result_path = os.path.join(tmpdir, 'result.json')
        # 保存结果到 JSON
        result_data = {
            'num_patients': sample_result.num_patients,
            'num_nurses': sample_result.num_nurses,
            'num_equipment': sample_result.num_equipment,
            'sim_params': sample_result.sim_params,
            'patient_events': [
                {
                    'patient_id': e.patient_id,
                    'event_type': e.event_type,
                    'start_time': e.start_time,
                    'end_time': e.end_time,
                    'resource_id': e.resource_id,
                    'priority': e.priority
                }
                for e in sample_result.patient_events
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
                for t in sample_result.nurse_tasks
            ],
            'equipment_usages': [
                {
                    'equipment_id': u.equipment_id,
                    'equipment_type': u.equipment_type,
                    'patient_id': u.patient_id,
                    'start_time': u.start_time,
                    'end_time': u.end_time
                }
                for u in sample_result.equipment_usages
            ]
        }
        with open(result_path, 'w', encoding='utf-8') as f:
            json.dump(result_data, f)
        yield tmpdir


class TestGanttChartGenerator:
    """测试甘特图生成器"""

    def test_patient_gantt_generation(self, sample_result):
        """测试患者甘特图生成：验证能正确生成 Plotly Figure 对象"""
        generator = GanttChartGenerator()

        # 生成患者甘特图
        fig = generator.generate_patient_gantt(sample_result)

        assert fig is not None
        assert hasattr(fig, 'data')
        assert len(fig.data) > 0, "甘特图应该有数据"

        # 验证数据点数量（每个事件一个trace）
        expected_traces = len(sample_result.patient_events)
        assert len(fig.data) == expected_traces, \
            f"期望 {expected_traces} 个数据点，实际 {len(fig.data)} 个"

    def test_patient_gantt_with_output_path(self, sample_result):
        """测试患者甘特图生成并保存到文件"""
        generator = GanttChartGenerator()

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, 'patient_gantt.html')
            fig = generator.generate_patient_gantt(sample_result, output_path)

            assert os.path.exists(output_path), "HTML 文件应该被创建"
            assert os.path.getsize(output_path) > 0, "HTML 文件不应为空"

    def test_patient_gantt_save_png(self, sample_result):
        """测试患者甘特图导出为 PNG"""
        generator = GanttChartGenerator()

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, 'patient_gantt.png')
            fig = generator.generate_patient_gantt(sample_result, output_path)

            # PNG 导出可能失败如果没有 kaleido
            # 所以如果文件不存在但不报错也是可接受的
            if os.path.exists(output_path):
                assert os.path.getsize(output_path) > 0

    def test_color_map_defined(self):
        """测试颜色映射表已定义"""
        generator = GanttChartGenerator()

        assert hasattr(generator, 'color_map')
        assert len(generator.color_map) > 0

        # 验证所有事件类型都有颜色
        for event_type in EventType:
            assert event_type.value in generator.color_map, \
                f"事件类型 {event_type.value} 应该有对应颜色"


class TestMultiDimensionalGantt:
    """测试多维度甘特图"""

    def test_multi_dimensional_gantt_generation(self, sample_result):
        """测试多维度甘特图生成：患者流转+护士+设备三维度"""
        generator = GanttChartGenerator()

        # 生成多维度甘特图
        fig = generator.generate_multi_dimensional_gantt(sample_result)

        assert fig is not None
        assert hasattr(fig, 'data')
        # 三个维度加起来应该有很多数据点
        total_traces = len(fig.data)
        assert total_traces > len(sample_result.patient_events), \
            "多维度甘特图应该有患者、护士、设备所有数据"

    def test_multi_dimensional_gantt_with_output(self, sample_result):
        """测试多维度甘特图保存到 HTML"""
        generator = GanttChartGenerator()

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, 'multi_gantt.html')
            fig = generator.generate_multi_dimensional_gantt(sample_result, output_path)

            assert os.path.exists(output_path)
            assert os.path.getsize(output_path) > 0

    def test_resource_utilization_chart(self, sample_result):
        """测试资源利用率图表生成"""
        generator = GanttChartGenerator()

        fig = generator.generate_resource_utilization_chart(sample_result)

        assert fig is not None
        assert hasattr(fig, 'data')
        # 应该有三条线：护士、设备、床位
        assert len(fig.data) == 3, "资源利用率图应该有3条线"


class TestBottleneckAnalyzer:
    """测试瓶颈分析器"""

    def test_calculate_wait_times(self, sample_result):
        """测试各环节等待时间计算"""
        analyzer = BottleneckAnalyzer()

        wait_times = analyzer.calculate_wait_times(sample_result)

        assert isinstance(wait_times, dict)
        assert '分诊' in wait_times
        assert '处置' in wait_times
        assert '检查' in wait_times
        assert '转运' in wait_times

        # 验证统计字段
        for stage in ['分诊', '处置', '检查', '转运']:
            assert 'mean' in wait_times[stage]
            assert 'min' in wait_times[stage]
            assert 'max' in wait_times[stage]
            assert 'count' in wait_times[stage]

    def test_identify_bottleneck_resources(self, sample_result):
        """测试瓶颈资源识别"""
        analyzer = BottleneckAnalyzer()

        bottlenecks = analyzer.identify_bottleneck_resources(sample_result, utilization_threshold=0.8)

        assert isinstance(bottlenecks, dict)
        assert '护士' in bottlenecks
        assert '设备' in bottlenecks
        assert '床位' in bottlenecks

        # 每个值应该是列表
        assert isinstance(bottlenecks['护士'], list)
        assert isinstance(bottlenecks['设备'], list)
        assert isinstance(bottlenecks['床位'], list)

    def test_rank_bottlenecks(self, sample_result):
        """测试瓶颈环节排序"""
        analyzer = BottleneckAnalyzer()

        ranked = analyzer.rank_bottlenecks(sample_result)

        assert isinstance(ranked, list)

        # 如果有瓶颈，应该按严重程度排序
        if ranked:
            # 验证每个元素有必要的字段
            for item in ranked:
                assert 'stage' in item
                assert 'mean_wait_time' in item
                assert 'severity' in item

    def test_generate_bottleneck_report(self, sample_result):
        """测试瓶颈分析报告生成"""
        analyzer = BottleneckAnalyzer()

        report = analyzer.generate_bottleneck_report(sample_result)

        assert isinstance(report, str)
        assert len(report) > 0
        assert '急诊抢救室瓶颈分析报告' in report
        assert '各环节等待时间统计' in report

    def test_generate_bottleneck_report_with_file(self, sample_result):
        """测试瓶颈分析报告保存到文件"""
        analyzer = BottleneckAnalyzer()

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, 'bottleneck_report.md')
            report = analyzer.generate_bottleneck_report(sample_result, output_path)

            assert os.path.exists(output_path)
            with open(output_path, 'r', encoding='utf-8') as f:
                content = f.read()
            assert len(content) > 0
            assert '急诊抢救室瓶颈分析报告' in content

    def test_calculate_utilization_over_time(self, sample_result):
        """测试时间维度利用率计算（热力图数据）"""
        analyzer = BottleneckAnalyzer()

        util_data = analyzer.calculate_utilization_over_time(sample_result, time_interval=30.0)

        assert 'time_intervals' in util_data
        assert 'nurse_matrix' in util_data
        assert 'equipment_matrix' in util_data


class TestMultiScenarioComparator:
    """测试多方案比对器"""

    def test_run_multiple_scenarios(self):
        """测试多方案仿真运行"""
        comparator = MultiScenarioComparator()

        base_config = SimulationConfig(
            resources=ResourceConfig(
                num_beds=3,
                num_nurses=4,
                num_equipment={"心电监护仪": 2}
            ),
            n_patients=3,
            random_seed=42
        )

        scenarios = [
            {'name': '保守方案', 'num_beds': 2, 'num_nurses': 3},
            {'name': '标准方案', 'num_beds': 3, 'num_nurses': 4},
            {'name': '扩充方案', 'num_beds': 5, 'num_nurses': 6}
        ]

        results = comparator.run_multiple_scenarios(
            base_config, scenarios, n_runs_per_scenario=2
        )

        assert len(results) == 3
        assert results[0]['scenario_name'] == '保守方案'
        assert results[1]['scenario_name'] == '标准方案'
        assert results[2]['scenario_name'] == '扩充方案'

    def test_generate_comparison_table(self):
        """测试比对表格生成"""
        comparator = MultiScenarioComparator()

        base_config = SimulationConfig(
            resources=ResourceConfig(num_beds=3, num_nurses=4),
            n_patients=3,
            random_seed=42
        )

        scenarios = [
            {'name': '方案A', 'num_beds': 2},
            {'name': '方案B', 'num_beds': 4}
        ]

        results = comparator.run_multiple_scenarios(
            base_config, scenarios, n_runs_per_scenario=2
        )

        df = comparator.generate_comparison_table(results)

        assert df is not None
        assert len(df) == 2
        assert '方案名称' in df.columns
        assert '平均等待时间(分钟)' in df.columns
        assert '护士利用率(%)' in df.columns

    def test_generate_comparison_table_with_file(self):
        """测试比对表格保存到 CSV"""
        comparator = MultiScenarioComparator()

        base_config = SimulationConfig(
            resources=ResourceConfig(num_beds=3, num_nurses=4),
            n_patients=3,
            random_seed=42
        )

        scenarios = [
            {'name': '方案A', 'num_beds': 2},
            {'name': '方案B', 'num_beds': 4}
        ]

        results = comparator.run_multiple_scenarios(
            base_config, scenarios, n_runs_per_scenario=2
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, 'comparison.csv')
            df = comparator.generate_comparison_table(results, output_path)

            assert os.path.exists(output_path)
            assert os.path.getsize(output_path) > 0

    def test_generate_comparison_chart(self):
        """测试比对图表生成"""
        comparator = MultiScenarioComparator()

        base_config = SimulationConfig(
            resources=ResourceConfig(num_beds=3, num_nurses=4),
            n_patients=3,
            random_seed=42
        )

        scenarios = [
            {'name': '方案A', 'num_beds': 2},
            {'name': '方案B', 'num_beds': 4}
        ]

        results = comparator.run_multiple_scenarios(
            base_config, scenarios, n_runs_per_scenario=2
        )

        fig = comparator.generate_comparison_chart(results)

        assert fig is not None
        assert hasattr(fig, 'data')
        # 2x2 子图，所以有4组数据
        assert len(fig.data) == 4

    def test_recommend_best_scenario(self):
        """测试最优方案推荐"""
        comparator = MultiScenarioComparator()

        base_config = SimulationConfig(
            resources=ResourceConfig(num_beds=3, num_nurses=4),
            n_patients=3,
            random_seed=42
        )

        scenarios = [
            {'name': '保守方案', 'num_beds': 2, 'num_nurses': 3},
            {'name': '标准方案', 'num_beds': 3, 'num_nurses': 4},
            {'name': '扩充方案', 'num_beds': 5, 'num_nurses': 6}
        ]

        results = comparator.run_multiple_scenarios(
            base_config, scenarios, n_runs_per_scenario=2
        )

        recommendation = comparator.recommend_best_scenario(results)

        assert 'recommended' in recommendation
        assert 'scores' in recommendation
        assert recommendation['recommended'] is not None
        assert len(recommendation['scores']) == 3

    def test_save_comparison_report(self):
        """测试比对报告保存"""
        comparator = MultiScenarioComparator()

        base_config = SimulationConfig(
            resources=ResourceConfig(num_beds=3, num_nurses=4),
            n_patients=3,
            random_seed=42
        )

        scenarios = [
            {'name': '方案A', 'num_beds': 2},
            {'name': '方案B', 'num_beds': 4}
        ]

        results = comparator.run_multiple_scenarios(
            base_config, scenarios, n_runs_per_scenario=2
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, 'comparison_report.md')
            report = comparator.save_comparison_report(results, output_path)

            assert os.path.exists(output_path)
            with open(output_path, 'r', encoding='utf-8') as f:
                content = f.read()
            assert len(content) > 0
            assert '多方案比对分析报告' in content


class TestExportManager:
    """测试数据导出管理器"""

    def test_export_patient_events_to_excel(self, sample_result):
        """测试患者事件导出到 Excel"""
        exporter = ExportManager()

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, 'patient_events.xlsx')
            exporter.export_patient_events_to_excel(sample_result, output_path)

            assert os.path.exists(output_path)
            assert os.path.getsize(output_path) > 0

    def test_export_nurse_tasks_to_excel(self, sample_result):
        """测试护士任务导出到 Excel"""
        exporter = ExportManager()

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, 'nurse_tasks.xlsx')
            exporter.export_nurse_tasks_to_excel(sample_result, output_path)

            assert os.path.exists(output_path)
            assert os.path.getsize(output_path) > 0

    def test_export_equipment_usage_to_excel(self, sample_result):
        """测试设备使用导出到 Excel"""
        exporter = ExportManager()

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, 'equipment_usage.xlsx')
            exporter.export_equipment_usage_to_excel(sample_result, output_path)

            assert os.path.exists(output_path)
            assert os.path.getsize(output_path) > 0

    def test_export_all_to_csv(self, sample_result):
        """测试导出所有数据到 CSV"""
        exporter = ExportManager()

        with tempfile.TemporaryDirectory() as tmpdir:
            exporter.export_all_to_csv(sample_result, tmpdir)

            # 应该有3个 CSV 文件
            assert os.path.exists(os.path.join(tmpdir, 'patient_events.csv'))
            assert os.path.exists(os.path.join(tmpdir, 'nurse_tasks.csv'))
            assert os.path.exists(os.path.join(tmpdir, 'equipment_usage.csv'))

            # 验证文件非空
            assert os.path.getsize(os.path.join(tmpdir, 'patient_events.csv')) > 0
            assert os.path.getsize(os.path.join(tmpdir, 'nurse_tasks.csv')) > 0
            assert os.path.getsize(os.path.join(tmpdir, 'equipment_usage.csv')) > 0

    def test_export_summary_to_json(self, sample_result):
        """测试汇总统计导出到 JSON"""
        exporter = ExportManager()

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, 'summary.json')
            exporter.export_summary_to_json(sample_result, output_path)

            assert os.path.exists(output_path)
            assert os.path.getsize(output_path) > 0

            # 验证 JSON 格式正确
            with open(output_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            assert 'simulation_info' in data
            assert 'wait_times' in data
            assert 'bottlenecks' in data
            assert 'resource_utilization' in data


class TestReportIntegration:
    """集成测试：验证各模块协同工作"""

    def test_full_report_workflow(self):
        """测试完整报告生成流程"""
        # 1. 运行仿真
        config = SimulationConfig(
            resources=ResourceConfig(
                num_beds=3,
                num_nurses=4,
                num_equipment={"心电监护仪": 2}
            ),
            n_patients=5,
            random_seed=123
        )
        result = run_simulation(config, n_patients=5, seed=123)

        # 2. 生成甘特图
        gantt_gen = GanttChartGenerator()
        fig = gantt_gen.generate_patient_gantt(result)
        assert len(fig.data) > 0

        # 3. 瓶颈分析
        analyzer = BottleneckAnalyzer()
        bottlenecks = analyzer.rank_bottlenecks(result)
        assert isinstance(bottlenecks, list)

        # 4. 多方案比对
        comparator = MultiScenarioComparator()
        scenarios = [
            {'name': '方案1', 'num_beds': 3, 'num_nurses': 4},
            {'name': '方案2', 'num_beds': 5, 'num_nurses': 6}
        ]
        compare_results = comparator.run_multiple_scenarios(
            config, scenarios, n_runs_per_scenario=2
        )
        assert len(compare_results) == 2

        # 5. 数据导出
        exporter = ExportManager()
        with tempfile.TemporaryDirectory() as tmpdir:
            exporter.export_summary_to_json(
                result,
                os.path.join(tmpdir, 'summary.json')
            )
            exporter.export_all_to_csv(result, tmpdir)
            assert os.path.exists(os.path.join(tmpdir, 'summary.json'))

    def test_empty_result_handling(self):
        """测试空结果的处理"""
        # 创建空结果的模拟场景
        from emergency_rescue_sim.models import SimulationResult

        empty_result = SimulationResult(
            patient_events=[],
            nurse_tasks=[],
            equipment_usages=[],
            sim_params={}
        )
        # num_patients, num_nurses, num_equipment 是 @property，不能直接设置
        # 它们是根据列表自动计算的

        # 甘特图生成器应该能处理空结果
        generator = GanttChartGenerator()
        fig = generator.generate_patient_gantt(empty_result)
        assert fig is not None

        # 瓶颈分析器也应该能处理空结果
        analyzer = BottleneckAnalyzer()
        wait_times = analyzer.calculate_wait_times(empty_result)
        assert isinstance(wait_times, dict)


if __name__ == '__main__':
    pytest.main([__file__, '-v'])