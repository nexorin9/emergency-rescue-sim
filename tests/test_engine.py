"""
仿真引擎单元测试
测试 SimPy 引擎初始化、资源创建、患者流程、结果收集
"""

import sys
import os

# 添加 src 目录到 Python 路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

import pytest
import simpy
from emergency_rescue_sim.config import (
    SimulationConfig,
    ResourceConfig,
    ProcessTimeConfig,
    ArrivalConfig
)
from emergency_rescue_sim.engine import EmergencySimulationEngine, run_simulation
from emergency_rescue_sim.models import EventType, PatientEvent, NurseTask, EquipmentUsage


class TestEngineInitialization:
    """测试引擎初始化"""

    def test_engine_initialization(self):
        """测试引擎初始化：验证 EmergencySimulationEngine 能正确初始化并持有配置"""
        config = SimulationConfig(
            n_patients=10,
            random_seed=42
        )
        engine = EmergencySimulationEngine(config)

        assert engine.config is not None
        assert engine.config.n_patients == 10
        assert engine.config.random_seed == 42
        assert engine.env is None  # 环境尚未创建
        assert engine.patient_events == []
        assert engine.nurse_tasks == []
        assert engine.equipment_usages == []
        assert engine.bed_resources == []
        assert engine.nurse_resources == []
        assert engine.equipment_resources == {}

    def test_engine_initialization_with_custom_config(self):
        """测试自定义配置的引擎初始化"""
        resources = ResourceConfig(
            num_beds=5,
            num_nurses=8,
            num_equipment={"心电监护仪": 3, "呼吸机": 2}
        )
        process_times = ProcessTimeConfig(
            triage_time_mean=3.0,
            treatment_time_mean=20.0
        )
        arrival = ArrivalConfig(
            arrival_rate=1.5,
            priority_distribution={1: 0.2, 2: 0.3, 3: 0.3, 4: 0.2}
        )
        config = SimulationConfig(
            resources=resources,
            process_times=process_times,
            arrival=arrival,
            n_patients=20,
            random_seed=123
        )

        engine = EmergencySimulationEngine(config)

        assert engine.config.resources.num_beds == 5
        assert engine.config.resources.num_nurses == 8
        assert engine.config.resources.num_equipment == {"心电监护仪": 3, "呼吸机": 2}
        assert engine.config.process_times.triage_time_mean == 3.0
        assert engine.config.arrival.arrival_rate == 1.5
        assert engine.config.n_patients == 20
        assert engine.config.random_seed == 123


class TestResourceCreation:
    """测试资源创建"""

    def test_resource_creation(self):
        """测试 SimPy 资源创建：床位、护士、设备资源应正确创建"""
        config = SimulationConfig(
            resources=ResourceConfig(
                num_beds=3,
                num_nurses=4,
                num_equipment={"心电监护仪": 2, "呼吸机": 1}
            ),
            n_patients=5,
            random_seed=42
        )
        engine = EmergencySimulationEngine(config)
        env = simpy.Environment()
        engine.env = env
        engine.create_resources(env)

        # 验证床位资源
        assert len(engine.bed_resources) == 3
        for bed in engine.bed_resources:
            assert isinstance(bed, simpy.Resource)
            assert bed.capacity == 1

        # 验证护士资源
        assert len(engine.nurse_resources) == 4
        for nurse in engine.nurse_resources:
            assert isinstance(nurse, simpy.Resource)
            assert nurse.capacity == 1

        # 验证设备资源
        assert "心电监护仪" in engine.equipment_resources
        assert "呼吸机" in engine.equipment_resources
        assert len(engine.equipment_resources["心电监护仪"]) == 2
        assert len(engine.equipment_resources["呼吸机"]) == 1

        # 验证护士可用时间追踪
        assert len(engine._nurse_available_time) == 4
        assert "N1" in engine._nurse_available_time
        assert "N2" in engine._nurse_available_time
        assert "N3" in engine._nurse_available_time
        assert "N4" in engine._nurse_available_time

        # 验证设备可用时间追踪
        assert "心电监护仪_1" in engine._equipment_available_time
        assert "心电监护仪_2" in engine._equipment_available_time
        assert "呼吸机_1" in engine._equipment_available_time

    def test_resource_creation_empty_config(self):
        """测试最小配置的資源创建"""
        config = SimulationConfig(
            resources=ResourceConfig(
                num_beds=1,
                num_nurses=1,
                num_equipment={}
            ),
            n_patients=1,
            random_seed=42
        )
        engine = EmergencySimulationEngine(config)
        env = simpy.Environment()
        engine.env = env
        engine.create_resources(env)

        assert len(engine.bed_resources) == 1
        assert len(engine.nurse_resources) == 1
        assert engine.equipment_resources == {}


class TestPatientFlow:
    """测试患者流程（小规模仿真）"""

    def test_patient_flow_three_patients(self):
        """测试3个患者的完整仿真流程：验证所有事件类型正确生成"""
        config = SimulationConfig(
            resources=ResourceConfig(
                num_beds=2,
                num_nurses=2,
                num_equipment={"心电监护仪": 1}
            ),
            process_times=ProcessTimeConfig(
                triage_time_mean=2.0,
                triage_time_std=0.5,
                treatment_time_mean=5.0,
                treatment_time_std=1.0,
                examination_time_mean=3.0,
                examination_time_std=0.5,
                transfer_time_mean=1.0,
                transfer_time_std=0.2
            ),
            arrival=ArrivalConfig(
                arrival_rate=5.0,  # 快速到达
                priority_distribution={1: 0.0, 2: 0.0, 3: 1.0, 4: 0.0}
            ),
            n_patients=3,
            random_seed=999
        )

        result = run_simulation(config, n_patients=3, seed=999)

        # 验证患者数量
        assert result.num_patients == 3

        # 验证事件类型完整性：每个患者应有 到达、分诊、处置、检查、转运、离院
        event_types_per_patient = {}
        for event in result.patient_events:
            pid = event.patient_id
            if pid not in event_types_per_patient:
                event_types_per_patient[pid] = set()
            event_types_per_patient[pid].add(event.event_type)

        # 每个患者都应该有完整的事件链
        expected_events = {EventType.ARRIVAL.value, EventType.TRIAGE.value,
                          EventType.TREATMENT.value, EventType.EXAMINATION.value,
                          EventType.TRANSFER.value, EventType.DISCHARGE.value}

        for pid, events in event_types_per_patient.items():
            assert events == expected_events, f"Patient {pid} missing events: {expected_events - events}"

    def test_patient_flow_events_have_valid_times(self):
        """测试患者流程事件时间有效性：事件结束时间应 >= 开始时间"""
        config = SimulationConfig(
            n_patients=3,
            random_seed=42
        )
        result = run_simulation(config, n_patients=3, seed=42)

        for event in result.patient_events:
            assert event.end_time >= event.start_time, \
                f"Event {event.event_type} for patient {event.patient_id}: end_time < start_time"

    def test_patient_flow_nurse_tasks_created(self):
        """测试患者流程生成护士任务"""
        config = SimulationConfig(
            resources=ResourceConfig(
                num_beds=2,
                num_nurses=3
            ),
            n_patients=3,
            random_seed=42
        )
        result = run_simulation(config, n_patients=3, seed=42)

        # 应有护士任务记录
        assert len(result.nurse_tasks) > 0, "No nurse tasks recorded"

        # 每个护士任务应有有效的 nurse_id
        for task in result.nurse_tasks:
            assert task.nurse_id.startswith("N"), f"Invalid nurse_id: {task.nurse_id}"
            assert task.end_time >= task.start_time

    def test_patient_flow_equipment_usage_created(self):
        """测试患者流程生成设备使用记录"""
        config = SimulationConfig(
            resources=ResourceConfig(
                num_equipment={"心电监护仪": 2}
            ),
            n_patients=3,
            random_seed=42
        )
        result = run_simulation(config, n_patients=3, seed=42)

        # 应有设备使用记录
        assert len(result.equipment_usages) > 0, "No equipment usage recorded"

        # 设备ID格式验证
        for usage in result.equipment_usages:
            assert usage.equipment_id.startswith("心电监护仪_"), \
                f"Invalid equipment_id: {usage.equipment_id}"
            assert usage.equipment_type == "心电监护仪"
            assert usage.end_time >= usage.start_time


class TestResultCollection:
    """测试结果收集完整性"""

    def test_result_collection_all_lists_present(self):
        """测试结果包含所有必要的列表字段"""
        config = SimulationConfig(n_patients=5, random_seed=42)
        result = run_simulation(config, n_patients=5, seed=42)

        assert hasattr(result, 'patient_events')
        assert hasattr(result, 'nurse_tasks')
        assert hasattr(result, 'equipment_usages')
        assert hasattr(result, 'sim_params')

        assert isinstance(result.patient_events, list)
        assert isinstance(result.nurse_tasks, list)
        assert isinstance(result.equipment_usages, list)
        assert isinstance(result.sim_params, dict)

    def test_result_collection_sim_params(self):
        """测试仿真参数被正确记录"""
        config = SimulationConfig(
            resources=ResourceConfig(num_beds=4, num_nurses=6),
            n_patients=10,
            random_seed=12345
        )
        result = run_simulation(config, n_patients=10, seed=12345)

        assert result.sim_params['n_patients'] == 10
        assert result.sim_params['num_beds'] == 4
        assert result.sim_params['num_nurses'] == 6
        assert result.sim_params['random_seed'] == 12345

    def test_result_collection_patient_events_count(self):
        """测试患者事件数量：每个患者6个事件（到达/分诊/处置/检查/转运/离院）"""
        config = SimulationConfig(n_patients=5, random_seed=42)
        result = run_simulation(config, n_patients=5, seed=42)

        # 每个患者应有 6 个事件
        expected_event_count = 5 * 6
        actual_event_count = len(result.patient_events)
        assert actual_event_count == expected_event_count, \
            f"Expected {expected_event_count} events, got {actual_event_count}"

    def test_result_get_utilization(self):
        """测试资源利用率计算"""
        config = SimulationConfig(
            resources=ResourceConfig(
                num_beds=3,
                num_nurses=5,
                num_equipment={"心电监护仪": 4}
            ),
            n_patients=5,
            random_seed=42
        )

        # 运行仿真
        result = run_simulation(config, n_patients=5, seed=42)

        # 创建引擎并设置结果以测试利用率计算
        engine = EmergencySimulationEngine(config)
        engine.patient_events = result.patient_events
        engine.nurse_tasks = result.nurse_tasks
        engine.equipment_usages = result.equipment_usages

        # 获取利用率
        utilization = engine.get_utilization()

        assert 'beds' in utilization
        assert 'nurses' in utilization
        assert 'equipment' in utilization

        assert 'utilization_rate' in utilization['beds']
        assert 'utilization_rate' in utilization['nurses']
        assert 'utilization_rate' in utilization['equipment']

        # 利用率应在 0-1 范围内
        assert 0 <= utilization['beds']['utilization_rate'] <= 1
        assert 0 <= utilization['nurses']['utilization_rate'] <= 1
        assert 0 <= utilization['equipment']['utilization_rate'] <= 1

    def test_result_get_patient_throughput(self):
        """测试患者流转时间统计"""
        config = SimulationConfig(n_patients=5, random_seed=42)
        result = run_simulation(config, n_patients=5, seed=42)

        engine = EmergencySimulationEngine(config)
        engine.patient_events = result.patient_events
        throughput = engine.get_patient_throughput()

        # 验证各环节时间统计存在
        assert 'triage' in throughput
        assert 'treatment' in throughput
        assert 'examination' in throughput
        assert 'transfer' in throughput
        assert 'total' in throughput

        # 验证统计字段
        for stage in ['triage', 'treatment', 'examination', 'transfer', 'total']:
            assert 'mean' in throughput[stage]
            assert 'min' in throughput[stage]
            assert 'max' in throughput[stage]
            assert throughput[stage]['min'] <= throughput[stage]['mean'] <= throughput[stage]['max']


class TestDeterministicSeed:
    """测试随机种子一致性"""

    def test_deterministic_seed_same_results(self):
        """测试相同种子产生相同结果：两次运行同一配置应得到完全相同的患者事件"""
        config = SimulationConfig(n_patients=5, random_seed=42)

        result1 = run_simulation(config, n_patients=5, seed=42)
        result2 = run_simulation(config, n_patients=5, seed=42)

        # 患者数量应相同
        assert result1.num_patients == result2.num_patients

        # 事件数量应相同
        assert len(result1.patient_events) == len(result2.patient_events)

        # 事件内容应完全相同（相同种子）
        for e1, e2 in zip(result1.patient_events, result2.patient_events):
            assert e1.patient_id == e2.patient_id
            assert e1.event_type == e2.event_type
            assert e1.start_time == e2.start_time
            assert e1.end_time == e2.end_time
            assert e1.priority == e2.priority

    def test_deterministic_seed_different_results(self):
        """测试不同种子产生不同结果"""
        config1 = SimulationConfig(n_patients=5, random_seed=111)
        config2 = SimulationConfig(n_patients=5, random_seed=222)

        result1 = run_simulation(config1, n_patients=5, seed=111)
        result2 = run_simulation(config2, n_patients=5, seed=222)

        # 至少有一个事件的时间戳不同
        times1 = [e.start_time for e in result1.patient_events]
        times2 = [e.start_time for e in result2.patient_events]
        assert times1 != times2, "Different seeds should produce different arrival times"

    def test_deterministic_seed_nurse_assignments(self):
        """测试相同种子产生相同的护士分配"""
        config = SimulationConfig(
            resources=ResourceConfig(num_nurses=3),
            n_patients=5,
            random_seed=42
        )

        result1 = run_simulation(config, n_patients=5, seed=42)
        result2 = run_simulation(config, n_patients=5, seed=42)

        for t1, t2 in zip(result1.nurse_tasks, result2.nurse_tasks):
            assert t1.nurse_id == t2.nurse_id
            assert t1.start_time == t2.start_time
            assert t1.end_time == t2.end_time


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
