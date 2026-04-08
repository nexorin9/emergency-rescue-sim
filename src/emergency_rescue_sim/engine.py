"""
仿真引擎模块
基于 SimPy 的离散事件仿真引擎
"""

import simpy
import random
from typing import Optional, Dict, Any, List
import numpy as np

from .config import SimulationConfig, get_logger
from .models import (
    PatientEvent,
    NurseTask,
    EquipmentUsage,
    SimulationResult,
    EventType
)

# 获取本模块 logger
logger = get_logger(__name__)


class EmergencySimulationEngine:
    """
    急诊抢救室离散事件仿真引擎

    使用 SimPy 实现患者到达、分诊、处置、检查、转运等流程的仿真
    """

    def __init__(self, config: SimulationConfig):
        """
        初始化仿真引擎

        Args:
            config: 仿真配置对象
        """
        logger.info("初始化急诊抢救室仿真引擎...")
        self.config = config
        self.env = None
        self.bed_resources = []
        self.nurse_resources = []
        self.equipment_resources = {}

        # 事件记录器
        self.patient_events = []
        self.nurse_tasks = []
        self.equipment_usages = []

        # 患者追踪
        self.patient_data = {}  # patient_id -> {arrival_time, priority, process_times}

        # SimPy 资源追踪
        self._nurse_available_time = {}
        self._equipment_available_time = {}

        logger.info(
            f"仿真配置: 床位={config.resources.num_beds}, "
            f"护士={config.resources.num_nurses}, "
            f"设备={config.resources.num_equipment}, "
            f"患者数={config.n_patients}"
        )

    def create_resources(self, env: simpy.Environment) -> None:
        """
        创建 SimPy 资源池

        Args:
            env: SimPy 环境
        """
        logger.info("创建 SimPy 资源池...")
        # 创建床位资源
        self.bed_resources = [
            simpy.Resource(env, capacity=1)
            for _ in range(self.config.resources.num_beds)
        ]
        logger.debug(f"已创建 {len(self.bed_resources)} 个床位资源")

        # 创建护士资源
        self.nurse_resources = [
            simpy.Resource(env, capacity=1)
            for _ in range(self.config.resources.num_nurses)
        ]
        logger.debug(f"已创建 {len(self.nurse_resources)} 个护士资源")

        # 创建设备资源池
        self.equipment_resources = {}
        for equip_type, count in self.config.resources.num_equipment.items():
            self.equipment_resources[equip_type] = [
                simpy.Resource(env, capacity=1)
                for _ in range(count)
            ]
            logger.debug(f"已创建 {count} 个 {equip_type} 资源")

        # 初始化护士可用时间
        self._nurse_available_time = {
            f"N{i+1}": 0.0 for i in range(self.config.resources.num_nurses)
        }

        # 初始化设备可用时间
        self._equipment_available_time = {}
        for equip_type, count in self.config.resources.num_equipment.items():
            for i in range(count):
                self._equipment_available_time[f"{equip_type}_{i+1}"] = 0.0

        logger.info("资源池创建完成")

    def _generate_patient_arrivals(self, n_patients: int) -> List[Dict[str, Any]]:
        """
        生成患者到达数据

        Args:
            n_patients: 患者数量

        Returns:
            患者数据列表
        """
        patients = []
        arrival_rate = self.config.arrival.arrival_rate
        priorities = list(self.config.arrival.priority_distribution.keys())
        weights = list(self.config.arrival.priority_distribution.values())

        current_time = 0.0
        for i in range(n_patients):
            # 指数分布的到达间隔
            interval = random.expovariate(1.0 / arrival_rate)
            current_time += interval

            # 随机优先级
            priority = random.choices(priorities, weights=weights)[0]

            # 生成各环节处理时间
            triage_time = max(1.0, random.gauss(
                self.config.process_times.triage_time_mean,
                self.config.process_times.triage_time_std
            ))
            treatment_time = max(5.0, random.lognormvariate(
                np.log(self.config.process_times.treatment_time_mean),
                self.config.process_times.treatment_time_std / self.config.process_times.treatment_time_mean
            ))
            examination_time = max(3.0, random.gauss(
                self.config.process_times.examination_time_mean,
                self.config.process_times.examination_time_std
            ))
            transfer_time = max(2.0, random.gauss(
                self.config.process_times.transfer_time_mean,
                self.config.process_times.transfer_time_std
            ))

            patients.append({
                'patient_id': f"P{i+1:04d}",
                'arrival_time': current_time,
                'priority': priority,
                'process_times': {
                    'triage': triage_time,
                    'treatment': treatment_time,
                    'examination': examination_time,
                    'transfer': transfer_time
                }
            })

        return patients

    def patient_arrival_process(
        self,
        env: simpy.Environment,
        patient_id: str,
        arrival_time: float,
        priority: int,
        process_times: Dict[str, float]
    ) -> None:
        """
        患者到达子流程

        Args:
            env: SimPy 环境
            patient_id: 患者ID
            arrival_time: 到达时间
            priority: 优先级
            process_times: 各环节处理时间
        """
        # 等待到达时间
        yield env.timeout(arrival_time - env.now)

        logger.debug(f"患者 {patient_id} 到达（优先级={priority}，时间={env.now:.2f}）")

        # 记录到达事件
        self.record_patient_event(
            event_type=EventType.ARRIVAL.value,
            patient_id=patient_id,
            start=env.now,
            end=env.now,
            resource_id=None,
            priority=priority
        )

        # 启动分诊流程
        env.process(self.triage_process(env, patient_id, priority, process_times))

    def triage_process(
        self,
        env: simpy.Environment,
        patient_id: str,
        priority: int,
        process_times: Dict[str, float]
    ) -> None:
        """
        分诊子流程

        Args:
            env: SimPy 环境
            patient_id: 患者ID
            priority: 优先级
            process_times: 各环节处理时间
        """
        triage_time = process_times['triage']

        # 使用第一个床位资源进行分诊
        bed = self.bed_resources[0]

        # 请求床位（使用 with 模式自动管理请求/释放）
        with bed.request() as request:
            yield request

            bed_id = f"BED_{self.bed_resources.index(bed) + 1}"
            triage_start = env.now

            logger.debug(f"患者 {patient_id} 开始分诊（床位={bed_id}，时长={triage_time:.2f}）")

            # 分诊处理
            yield env.timeout(triage_time)
            triage_end = env.now

            logger.debug(f"患者 {patient_id} 分诊完成（结束时间={triage_end:.2f}）")

            # 记录分诊事件
            self.record_patient_event(
                event_type=EventType.TRIAGE.value,
                patient_id=patient_id,
                start=triage_start,
                end=triage_end,
                resource_id=bed_id,
                priority=priority
            )

            # 记录护士任务
            nurse_id = self._find_least_busy_nurse(env.now)
            self.record_nurse_task(
                nurse_id=nurse_id,
                task_type=EventType.TRIAGE.value,
                patient_id=patient_id,
                start=triage_start,
                end=triage_end,
                priority=priority
            )

        # 启动处置流程（床位释放在 with 块结束时自动进行）
        env.process(self.treatment_process(env, patient_id, priority, process_times))

    def treatment_process(
        self,
        env: simpy.Environment,
        patient_id: str,
        priority: int,
        process_times: Dict[str, float]
    ) -> None:
        """
        处置子流程

        Args:
            env: SimPy 环境
            patient_id: 患者ID
            priority: 优先级
            process_times: 各环节处理时间
        """
        treatment_time = process_times['treatment']

        # 请求床位
        bed = self.bed_resources[0]
        with bed.request() as request:
            yield request

            bed_id = f"BED_{self.bed_resources.index(bed) + 1}"
            treatment_start = env.now

            logger.debug(f"患者 {patient_id} 开始处置（床位={bed_id}，时长={treatment_time:.2f}）")

            # 处置处理
            yield env.timeout(treatment_time)
            treatment_end = env.now

            logger.debug(f"患者 {patient_id} 处置完成（结束时间={treatment_end:.2f}）")

            # 记录处置事件
            self.record_patient_event(
                event_type=EventType.TREATMENT.value,
                patient_id=patient_id,
                start=treatment_start,
                end=treatment_end,
                resource_id=bed_id,
                priority=priority
            )

            # 记录护士任务
            nurse_id = self._find_available_nurse(env.now)
            self.record_nurse_task(
                nurse_id=nurse_id,
                task_type=EventType.TREATMENT.value,
                patient_id=patient_id,
                start=treatment_start,
                end=treatment_end,
                priority=priority
            )

        # 启动检查流程
        env.process(self.examination_process(env, patient_id, priority, process_times))

    def examination_process(
        self,
        env: simpy.Environment,
        patient_id: str,
        priority: int,
        process_times: Dict[str, float]
    ) -> None:
        """
        检查子流程

        Args:
            env: SimPy 环境
            patient_id: 患者ID
            priority: 优先级
            process_times: 各环节处理时间
        """
        examination_time = process_times['examination']
        exam_start = env.now

        # 等待设备
        equip_type = '心电监护仪'  # 默认设备类型
        equip_id, equipment = self._find_available_equipment(equip_type, exam_start)

        if equipment is None:
            # 等待设备空闲
            yield env.timeout(0.1)
            equip_id, equipment = self._find_available_equipment(equip_type, env.now)

        exam_end = exam_start + examination_time

        logger.debug(f"患者 {patient_id} 检查完成（设备={equip_id}，时长={examination_time:.2f}）")

        # 记录检查事件
        self.record_patient_event(
            event_type=EventType.EXAMINATION.value,
            patient_id=patient_id,
            start=exam_start,
            end=exam_end,
            resource_id=equip_id,
            priority=priority
        )

        # 记录设备使用
        self.record_equipment_usage(
            equipment_id=equip_id,
            equipment_type=equip_type,
            patient_id=patient_id,
            start=exam_start,
            end=exam_end
        )

        # 启动转运流程
        env.process(self.transfer_process(env, patient_id, priority, process_times))

    def transfer_process(
        self,
        env: simpy.Environment,
        patient_id: str,
        priority: int,
        process_times: Dict[str, float]
    ) -> None:
        """
        转运子流程

        Args:
            env: SimPy 环境
            patient_id: 患者ID
            priority: 优先级
            process_times: 各环节处理时间
        """
        transfer_time = process_times['transfer']
        transfer_start = env.now

        # 等待护士进行转运
        nurse_id = self._find_available_nurse(transfer_start)
        yield env.timeout(transfer_time)
        transfer_end = env.now

        logger.debug(f"患者 {patient_id} 转运完成（护士={nurse_id}，时长={transfer_time:.2f}）")

        # 记录转运事件
        self.record_patient_event(
            event_type=EventType.TRANSFER.value,
            patient_id=patient_id,
            start=transfer_start,
            end=transfer_end,
            resource_id=None,
            priority=priority
        )

        # 记录护士任务
        self.record_nurse_task(
            nurse_id=nurse_id,
            task_type=EventType.TRANSFER.value,
            patient_id=patient_id,
            start=transfer_start,
            end=transfer_end,
            priority=priority
        )

        # 记录离院事件
        self.record_patient_event(
            event_type=EventType.DISCHARGE.value,
            patient_id=patient_id,
            start=transfer_end,
            end=transfer_end,
            resource_id=None,
            priority=priority
        )

        logger.debug(f"患者 {patient_id} 离院（总停留时间={transfer_end:.2f}）")

    def _find_available_bed(self, current_time: float) -> Optional[simpy.Resource]:
        """找到当前可用的床位"""
        for bed in self.bed_resources:
            if not bed.users:
                return bed
        return None

    def _find_available_nurse(self, current_time: float) -> str:
        """找到当前可用的护士"""
        available_nurses = [
            (nid, self._nurse_available_time[nid])
            for nid in self._nurse_available_time
            if self._nurse_available_time[nid] <= current_time
        ]
        if available_nurses:
            # 返回最早可用的护士
            available_nurses.sort(key=lambda x: x[1])
            return available_nurses[0][0]
        # 如果都忙，返回最不忙的
        return min(self._nurse_available_time, key=self._nurse_available_time.get)

    def _find_least_busy_nurse(self, current_time: float) -> str:
        """找到最不忙的护士（当前任务最少的）"""
        return min(self._nurse_available_time, key=self._nurse_available_time.get)

    def _find_available_equipment(
        self,
        equip_type: str,
        current_time: float
    ) -> tuple:
        """找到当前可用的设备"""
        resources = self.equipment_resources.get(equip_type, [])
        for i, equip in enumerate(resources):
            if not equip.users:
                equip_id = f"{equip_type}_{i+1}"
                return equip_id, equip
        return None, None

    def record_patient_event(
        self,
        event_type: str,
        patient_id: str,
        start: float,
        end: float,
        resource_id: Optional[str],
        priority: int
    ) -> None:
        """记录患者事件"""
        event = PatientEvent(
            patient_id=patient_id,
            event_type=event_type,
            start_time=start,
            end_time=end,
            resource_id=resource_id,
            priority=priority
        )
        self.patient_events.append(event)

    def record_nurse_task(
        self,
        nurse_id: str,
        task_type: str,
        patient_id: str,
        start: float,
        end: float,
        priority: int
    ) -> None:
        """记录护士任务"""
        task = NurseTask(
            nurse_id=nurse_id,
            task_type=task_type,
            patient_id=patient_id,
            start_time=start,
            end_time=end,
            priority=priority
        )
        self.nurse_tasks.append(task)

        # 更新护士可用时间
        if nurse_id in self._nurse_available_time:
            self._nurse_available_time[nurse_id] = end

    def record_equipment_usage(
        self,
        equipment_id: str,
        equipment_type: str,
        patient_id: str,
        start: float,
        end: float
    ) -> None:
        """记录设备使用"""
        usage = EquipmentUsage(
            equipment_id=equipment_id,
            equipment_type=equipment_type,
            patient_id=patient_id,
            start_time=start,
            end_time=end
        )
        self.equipment_usages.append(usage)

        # 更新设备可用时间
        if equipment_id in self._equipment_available_time:
            self._equipment_available_time[equipment_id] = end

    def get_result(self) -> SimulationResult:
        """返回仿真结果"""
        result = SimulationResult(
            patient_events=self.patient_events,
            nurse_tasks=self.nurse_tasks,
            equipment_usages=self.equipment_usages,
            sim_params={
                'n_patients': self.config.n_patients,
                'num_beds': self.config.resources.num_beds,
                'num_nurses': self.config.resources.num_nurses,
                'num_equipment': self.config.resources.num_equipment,
                'random_seed': self.config.random_seed
            }
        )
        return result

    def get_utilization(self) -> Dict[str, Dict[str, float]]:
        """
        计算资源利用率统计

        Returns:
            资源利用率字典
        """
        if not self.patient_events:
            return {}

        total_time = max(e.end_time for e in self.patient_events)
        if total_time == 0:
            total_time = 1

        utilization = {}

        # 床位利用率
        bed_usage = sum(
            e.duration for e in self.patient_events
            if e.event_type in [EventType.TREATMENT.value, EventType.TRIAGE.value]
            and e.resource_id and 'BED' in e.resource_id
        )
        utilization['beds'] = {
            'total_usage': bed_usage,
            'num_beds': self.config.resources.num_beds,
            'utilization_rate': bed_usage / (total_time * self.config.resources.num_beds)
        }

        # 护士利用率
        nurse_usage = sum(t.duration for t in self.nurse_tasks)
        utilization['nurses'] = {
            'total_usage': nurse_usage,
            'num_nurses': self.config.resources.num_nurses,
            'utilization_rate': nurse_usage / (total_time * self.config.resources.num_nurses)
        }

        # 设备利用率
        equip_usage = sum(u.duration for u in self.equipment_usages)
        total_equip = sum(self.config.resources.num_equipment.values())
        utilization['equipment'] = {
            'total_usage': equip_usage,
            'num_equipment': total_equip,
            'utilization_rate': equip_usage / (total_time * total_equip) if total_equip > 0 else 0
        }

        return utilization

    def get_patient_throughput(self) -> Dict[str, Dict[str, float]]:
        """
        计算患者流转时间统计

        Returns:
            各环节时间统计字典
        """
        if not self.patient_events:
            return {}

        # 按患者分组
        patient_times = {}
        for event in self.patient_events:
            pid = event.patient_id
            if pid not in patient_times:
                patient_times[pid] = {}
            patient_times[pid][event.event_type] = event

        # 计算各环节平均时间
        triage_times = []
        treatment_times = []
        exam_times = []
        transfer_times = []
        total_times = []

        for pid, events in patient_times.items():
            if EventType.TRIAGE.value in events:
                triage_times.append(events[EventType.TRIAGE.value].duration)
            if EventType.TREATMENT.value in events:
                treatment_times.append(events[EventType.TREATMENT.value].duration)
            if EventType.EXAMINATION.value in events:
                exam_times.append(events[EventType.EXAMINATION.value].duration)
            if EventType.TRANSFER.value in events:
                transfer_times.append(events[EventType.TRANSFER.value].duration)

            # 计算总停留时间
            if EventType.ARRIVAL.value in events and EventType.DISCHARGE.value in events:
                total = events[EventType.DISCHARGE.value].end_time - events[EventType.ARRIVAL.value].start_time
                total_times.append(total)

        return {
            'triage': {
                'mean': sum(triage_times) / len(triage_times) if triage_times else 0,
                'min': min(triage_times) if triage_times else 0,
                'max': max(triage_times) if triage_times else 0
            },
            'treatment': {
                'mean': sum(treatment_times) / len(treatment_times) if treatment_times else 0,
                'min': min(treatment_times) if treatment_times else 0,
                'max': max(treatment_times) if treatment_times else 0
            },
            'examination': {
                'mean': sum(exam_times) / len(exam_times) if exam_times else 0,
                'min': min(exam_times) if exam_times else 0,
                'max': max(exam_times) if exam_times else 0
            },
            'transfer': {
                'mean': sum(transfer_times) / len(transfer_times) if transfer_times else 0,
                'min': min(transfer_times) if transfer_times else 0,
                'max': max(transfer_times) if transfer_times else 0
            },
            'total': {
                'mean': sum(total_times) / len(total_times) if total_times else 0,
                'min': min(total_times) if total_times else 0,
                'max': max(total_times) if total_times else 0
            }
        }


def run_simulation(
    config: SimulationConfig,
    n_patients: Optional[int] = None,
    data_source: Optional[str] = None,
    seed: Optional[int] = None
) -> SimulationResult:
    """
    运行仿真的主入口函数

    Args:
        config: 仿真配置
        n_patients: 患者数量（如果为 None 则使用 config.n_patients）
        data_source: 数据源（预留，支持从文件加载）
        seed: 随机种子（如果为 None 则使用 config.random_seed）

    Returns:
        SimulationResult 对象
    """
    logger.info("=" * 50)
    logger.info("开始急诊抢救室仿真...")
    logger.info("=" * 50)

    # 设置随机种子
    if seed is not None:
        config.random_seed = seed
    if config.random_seed is not None:
        random.seed(config.random_seed)
        np.random.seed(config.random_seed)
        logger.info(f"随机种子已设置为: {config.random_seed}")

    # 确定患者数
    if n_patients is None:
        n_patients = config.n_patients

    logger.info(f"仿真患者数量: {n_patients}")

    # 创建引擎
    engine = EmergencySimulationEngine(config)

    # 创建 SimPy 环境
    env = simpy.Environment()
    engine.env = env

    # 创建资源
    engine.create_resources(env)

    # 生成患者到达数据
    logger.info("生成患者到达数据...")
    patients = engine._generate_patient_arrivals(n_patients)
    logger.info(f"已生成 {len(patients)} 名患者的到达数据")

    # 启动所有患者流程
    logger.info("启动患者流程...")
    for patient in patients:
        env.process(engine.patient_arrival_process(
            env=env,
            patient_id=patient['patient_id'],
            arrival_time=patient['arrival_time'],
            priority=patient['priority'],
            process_times=patient['process_times']
        ))

    # 运行仿真
    logger.info("仿真运行中...")
    env.run()
    logger.info("仿真完成！")

    # 统计结果
    result = engine.get_result()
    logger.info(f"患者事件记录数: {len(result.patient_events)}")
    logger.info(f"护士任务记录数: {len(result.nurse_tasks)}")
    logger.info(f"设备使用记录数: {len(result.equipment_usages)}")

    return result