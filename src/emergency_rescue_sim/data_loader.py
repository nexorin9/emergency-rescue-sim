"""
数据加载模块
实现模拟数据生成器和真实数据加载器
"""

import os
import random
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass

import numpy as np
import pandas as pd
from faker import Faker

from .models import (
    PatientEvent,
    NurseTask,
    EquipmentUsage,
    EventType,
    Priority,
    SimulationResult
)
from .config import (
    SimulationConfig,
    ProcessTimeConfig,
    ResourceConfig,
    ArrivalConfig
)


fake = Faker('zh_CN')


@dataclass
class PatientData:
    """患者模拟数据结构"""
    patient_id: str
    priority: int
    arrival_time: float
    triage_time: float
    treatment_time: float
    examination_time: float
    transfer_time: float
    triage_nurse_id: Optional[str] = None
    treatment_bed_id: Optional[str] = None
    examination_equipment_id: Optional[str] = None
    transfer_nurse_id: Optional[str] = None


class SyntheticDataGenerator:
    """
    模拟患者数据生成器
    基于 Faker 库生成脱敏模拟数据
    """

    def __init__(self, config: Optional[SimulationConfig] = None, seed: Optional[int] = None):
        """
        初始化数据生成器

        Args:
            config: 仿真配置（用于获取时间分布参数）
            seed: 随机种子（用于结果复现）
        """
        self.config = config or SimulationConfig()
        if seed is not None:
            self.seed = seed
        else:
            self.seed = self.config.random_seed

        self._setup_random_seed()
        self._fake = Faker('zh_CN')

    def _setup_random_seed(self) -> None:
        """设置随机种子"""
        random.seed(self.seed)
        np.random.seed(self.seed)

    def generate_patient_arrivals(
        self,
        n: int,
        start_time: float = 0.0,
        end_time: Optional[float] = None
    ) -> List[Tuple[str, float, int]]:
        """
        生成 n 个患者到达事件

        Args:
            n: 患者数量
            start_time: 仿真开始时间（分钟）
            end_time: 仿真结束时间（分钟），如果为 None 则根据到达率自动计算

        Returns:
            List of (patient_id, arrival_time, priority) tuples
        """
        if end_time is None:
            # 根据到达率和患者数估算结束时间
            end_time = start_time + n * self.config.arrival.arrival_rate * 1.5

        # 生成到达时间间隔（指数分布）
        arrival_interval = self.config.arrival.arrival_rate
        intervals = np.random.exponential(arrival_interval, n)
        arrival_times = [start_time + sum(intervals[:i+1]) for i in range(n)]

        # 裁剪到 end_time 之内
        arrival_times = [t for t in arrival_times if t <= end_time]

        # 如果数量不够，补到 n 个
        while len(arrival_times) < n:
            last_time = arrival_times[-1] if arrival_times else start_time
            interval = np.random.exponential(arrival_interval)
            new_time = last_time + interval
            if new_time <= end_time:
                arrival_times.append(new_time)

        # 生成优先级
        priorities = list(self.config.arrival.priority_distribution.keys())
        weights = list(self.config.arrival.priority_distribution.values())
        priority_list = random.choices(priorities, weights=weights, k=len(arrival_times))

        # 生成患者ID
        patient_ids = [f"P{i+1:04d}" for i in range(len(arrival_times))]

        return list(zip(patient_ids, arrival_times, priority_list))

    def generate_process_times(
        self,
        patient_ids: List[str],
        process_config: Optional[ProcessTimeConfig] = None
    ) -> Dict[str, Dict[str, float]]:
        """
        为每个患者生成各环节处理时间

        Args:
            patient_ids: 患者ID列表
            process_config: 时间分布配置，如果为 None 则使用配置中的默认值

        Returns:
            Dict[patient_id, Dict[process_name, time]]
        """
        if process_config is None:
            process_config = self.config.process_times

        result = {}
        for patient_id in patient_ids:
            # 分诊时间（正态分布）
            triage_time = max(1.0, np.random.normal(
                process_config.triage_time_mean,
                process_config.triage_time_std
            ))

            # 处置时间（对数正态分布，更符合实际情况）
            treatment_time = max(5.0, np.random.lognormal(
                np.log(process_config.treatment_time_mean),
                process_config.treatment_time_std / process_config.treatment_time_mean
            ))

            # 检查时间（正态分布）
            examination_time = max(3.0, np.random.normal(
                process_config.examination_time_mean,
                process_config.examination_time_std
            ))

            # 转运时间（正态分布）
            transfer_time = max(2.0, np.random.normal(
                process_config.transfer_time_mean,
                process_config.transfer_time_std
            ))

            result[patient_id] = {
                'triage_time': triage_time,
                'treatment_time': treatment_time,
                'examination_time': examination_time,
                'transfer_time': transfer_time
            }

        return result

    def generate_nurse_assignments(
        self,
        patient_events: List[PatientEvent],
        n_nurses: int
    ) -> List[NurseTask]:
        """
        将患者分配给护士，生成 NurseTask 记录

        Args:
            patient_events: 患者事件列表
            n_nurses: 护士数量

        Returns:
            NurseTask 列表
        """
        nurse_tasks = []
        nurse_ids = [f"N{i+1}" for i in range(n_nurses)]

        # 按时间和优先级排序
        sorted_events = sorted(
            patient_events,
            key=lambda e: (e.start_time, e.priority)
        )

        # 简单轮转分配 + 优先级加权
        for event in sorted_events:
            if event.event_type == EventType.TRIAGE.value:
                # 分诊任务分配给最闲的护士
                nurse_id = self._find_least_busy_nurse(
                    nurse_tasks, nurse_ids, event.start_time
                )
                nurse_tasks.append(NurseTask(
                    nurse_id=nurse_id,
                    task_type=EventType.TRIAGE.value,
                    patient_id=event.patient_id,
                    start_time=event.start_time,
                    end_time=event.end_time,
                    priority=event.priority
                ))

            elif event.event_type == EventType.TREATMENT.value:
                # 处置任务分配（护士配合处置）
                nurse_id = self._find_available_nurse(
                    nurse_tasks, nurse_ids, event.start_time
                )
                if nurse_id:
                    nurse_tasks.append(NurseTask(
                        nurse_id=nurse_id,
                        task_type=EventType.TREATMENT.value,
                        patient_id=event.patient_id,
                        start_time=event.start_time,
                        end_time=event.end_time,
                        priority=event.priority
                    ))

            elif event.event_type == EventType.TRANSFER.value:
                # 转运任务分配
                nurse_id = self._find_available_nurse(
                    nurse_tasks, nurse_ids, event.start_time
                )
                if nurse_id:
                    nurse_tasks.append(NurseTask(
                        nurse_id=nurse_id,
                        task_type=EventType.TRANSFER.value,
                        patient_id=event.patient_id,
                        start_time=event.start_time,
                        end_time=event.end_time,
                        priority=event.priority
                    ))

        return nurse_tasks

    def _find_least_busy_nurse(
        self,
        existing_tasks: List[NurseTask],
        nurse_ids: List[str],
        reference_time: float
    ) -> str:
        """找到最不忙的护士（在参考时间点任务最少的）"""
        nurse_workload = {nid: 0.0 for nid in nurse_ids}

        for task in existing_tasks:
            if task.end_time <= reference_time:
                continue
            if task.start_time <= reference_time < task.end_time:
                # 在参考时间点正在执行的任务
                remaining = task.end_time - reference_time
                nurse_workload[task.nurse_id] += remaining

        return min(nurse_workload, key=nurse_workload.get)

    def _find_available_nurse(
        self,
        existing_tasks: List[NurseTask],
        nurse_ids: List[str],
        start_time: float
    ) -> Optional[str]:
        """找到在指定时间可用的护士"""
        for nurse_id in nurse_ids:
            is_available = True
            for task in existing_tasks:
                if task.nurse_id == nurse_id:
                    # 检查时间是否重叠
                    if not (start_time >= task.end_time or start_time + task.duration <= task.start_time):
                        is_available = False
                        break
            if is_available:
                return nurse_id

        # 如果都忙，返回最不忙的
        return self._find_least_busy_nurse(existing_tasks, nurse_ids, start_time)

    def generate_equipment_usage(
        self,
        patient_events: List[PatientEvent],
        equipment_pool: Dict[str, int]
    ) -> List[EquipmentUsage]:
        """
        将患者分配给设备，生成 EquipmentUsage 记录

        Args:
            patient_events: 患者事件列表
            equipment_pool: 设备池字典 {设备类型: 数量}

        Returns:
            EquipmentUsage 列表
        """
        equipment_usages = []

        # 创建设备ID列表
        all_equipment = []
        for equip_type, count in equipment_pool.items():
            for i in range(count):
                all_equipment.append((f"{equip_type}_{i+1}", equip_type))

        # 只处理检查事件
        exam_events = [
            e for e in patient_events
            if e.event_type == EventType.EXAMINATION.value
        ]

        # 设备追踪
        equipment_available_time = {eq_id: 0.0 for eq_id, _ in all_equipment}

        for event in exam_events:
            # 找到可用的设备
            available_equipment = [
                (eq_id, eq_type) for eq_id, eq_type in all_equipment
                if equipment_available_time[eq_id] <= event.start_time
            ]

            if available_equipment:
                eq_id, eq_type = available_equipment[0]
                equipment_available_time[eq_id] = event.end_time

                equipment_usages.append(EquipmentUsage(
                    equipment_id=eq_id,
                    equipment_type=eq_type,
                    patient_id=event.patient_id,
                    start_time=event.start_time,
                    end_time=event.end_time
                ))

        return equipment_usages

    def generate_full_synthetic_data(
        self,
        n_patients: Optional[int] = None,
        start_time: float = 0.0,
        end_time: Optional[float] = None
    ) -> SimulationResult:
        """
        生成完整的模拟数据

        Args:
            n_patients: 患者数量，如果为 None 则使用配置中的值
            start_time: 仿真开始时间
            end_time: 仿真结束时间

        Returns:
            SimulationResult 对象
        """
        if n_patients is None:
            n_patients = self.config.n_patients

        # 生成患者到达
        arrivals = self.generate_patient_arrivals(n_patients, start_time, end_time)

        # 生成处理时间
        patient_ids = [a[0] for a in arrivals]
        priorities = {a[0]: a[2] for a in arrivals}
        arrival_times = {a[0]: a[1] for a in arrivals}
        process_times = self.generate_process_times(patient_ids)

        # 构建患者事件
        patient_events = []
        current_times = {pid: arrival_times[pid] for pid in patient_ids}

        for patient_id in patient_ids:
            pt = process_times[patient_id]
            priority = priorities[patient_id]
            t = current_times[patient_id]

            # 到达事件
            patient_events.append(PatientEvent(
                patient_id=patient_id,
                event_type=EventType.ARRIVAL.value,
                start_time=t,
                end_time=t,
                priority=priority
            ))

            # 分诊事件
            triage_end = t + pt['triage_time']
            patient_events.append(PatientEvent(
                patient_id=patient_id,
                event_type=EventType.TRIAGE.value,
                start_time=t,
                end_time=triage_end,
                resource_id=f"BED_{patient_id}",  # 分诊时占用床位
                priority=priority
            ))
            t = triage_end

            # 处置事件
            treatment_end = t + pt['treatment_time']
            patient_events.append(PatientEvent(
                patient_id=patient_id,
                event_type=EventType.TREATMENT.value,
                start_time=t,
                end_time=treatment_end,
                resource_id=f"BED_{patient_id}",
                priority=priority
            ))
            t = treatment_end

            # 检查事件
            exam_end = t + pt['examination_time']
            patient_events.append(PatientEvent(
                patient_id=patient_id,
                event_type=EventType.EXAMINATION.value,
                start_time=t,
                end_time=exam_end,
                priority=priority
            ))
            t = exam_end

            # 转运事件
            transfer_end = t + pt['transfer_time']
            patient_events.append(PatientEvent(
                patient_id=patient_id,
                event_type=EventType.TRANSFER.value,
                start_time=t,
                end_time=transfer_end,
                priority=priority
            ))
            t = transfer_end

            # 离院事件
            patient_events.append(PatientEvent(
                patient_id=patient_id,
                event_type=EventType.DISCHARGE.value,
                start_time=t,
                end_time=t,
                priority=priority
            ))

        # 生成护士任务
        nurse_tasks = self.generate_nurse_assignments(
            patient_events,
            self.config.resources.num_nurses
        )

        # 生成设备使用
        equipment_usages = self.generate_equipment_usage(
            patient_events,
            self.config.resources.num_equipment
        )

        # 构建结果
        result = SimulationResult(
            patient_events=patient_events,
            nurse_tasks=nurse_tasks,
            equipment_usages=equipment_usages,
            sim_params={
                'n_patients': n_patients,
                'num_beds': self.config.resources.num_beds,
                'num_nurses': self.config.resources.num_nurses,
                'num_equipment': self.config.resources.num_equipment,
                'random_seed': self.seed,
                'start_time': start_time,
                'end_time': end_time or max(e.end_time for e in patient_events)
            }
        )

        return result


def load_from_excel(file_path: str) -> SimulationResult:
    """
    从 Excel 读取真实数据

    Args:
        file_path: Excel 文件路径

    Returns:
        SimulationResult 对象
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"文件不存在: {file_path}")

    # 读取 Excel
    excel_file = pd.ExcelFile(file_path)

    patient_events = []
    nurse_tasks = []
    equipment_usages = []

    # 读取患者事件
    if '患者事件' in excel_file.sheet_names:
        df_events = pd.read_excel(excel_file, sheet_name='患者事件')
        for _, row in df_events.iterrows():
            patient_events.append(PatientEvent(
                patient_id=str(row['patient_id']),
                event_type=str(row['event_type']),
                start_time=float(row['start_time']),
                end_time=float(row['end_time']),
                resource_id=str(row.get('resource_id', '')) if pd.notna(row.get('resource_id')) else None,
                priority=int(row.get('priority', 3))
            ))

    # 读取护士任务
    if '护士任务' in excel_file.sheet_names:
        df_nurses = pd.read_excel(excel_file, sheet_name='护士任务')
        for _, row in df_nurses.iterrows():
            nurse_tasks.append(NurseTask(
                nurse_id=str(row['nurse_id']),
                task_type=str(row['task_type']),
                patient_id=str(row['patient_id']),
                start_time=float(row['start_time']),
                end_time=float(row['end_time']),
                priority=int(row.get('priority', 3))
            ))

    # 读取设备使用
    if '设备使用' in excel_file.sheet_names:
        df_equipment = pd.read_excel(excel_file, sheet_name='设备使用')
        for _, row in df_equipment.iterrows():
            equipment_usages.append(EquipmentUsage(
                equipment_id=str(row['equipment_id']),
                equipment_type=str(row['equipment_type']),
                patient_id=str(row['patient_id']),
                start_time=float(row['start_time']),
                end_time=float(row['end_time'])
            ))

    return SimulationResult(
        patient_events=patient_events,
        nurse_tasks=nurse_tasks,
        equipment_usages=equipment_usages
    )


def load_from_csv(csv_dir: str) -> SimulationResult:
    """
    从 CSV 文件读取真实数据

    Args:
        csv_dir: CSV 文件所在目录

    Returns:
        SimulationResult 对象
    """
    patient_events = []
    nurse_tasks = []
    equipment_usages = []

    # 读取患者事件
    events_file = os.path.join(csv_dir, 'patient_events.csv')
    if os.path.exists(events_file):
        df_events = pd.read_csv(events_file)
        for _, row in df_events.iterrows():
            patient_events.append(PatientEvent(
                patient_id=str(row['patient_id']),
                event_type=str(row['event_type']),
                start_time=float(row['start_time']),
                end_time=float(row['end_time']),
                resource_id=str(row.get('resource_id', '')) if pd.notna(row.get('resource_id')) else None,
                priority=int(row.get('priority', 3))
            ))

    # 读取护士任务
    nurses_file = os.path.join(csv_dir, 'nurse_tasks.csv')
    if os.path.exists(nurses_file):
        df_nurses = pd.read_csv(nurses_file)
        for _, row in df_nurses.iterrows():
            nurse_tasks.append(NurseTask(
                nurse_id=str(row['nurse_id']),
                task_type=str(row['task_type']),
                patient_id=str(row['patient_id']),
                start_time=float(row['start_time']),
                end_time=float(row['end_time']),
                priority=int(row.get('priority', 3))
            ))

    # 读取设备使用
    equipment_file = os.path.join(csv_dir, 'equipment_usage.csv')
    if os.path.exists(equipment_file):
        df_equipment = pd.read_csv(equipment_file)
        for _, row in df_equipment.iterrows():
            equipment_usages.append(EquipmentUsage(
                equipment_id=str(row['equipment_id']),
                equipment_type=str(row['equipment_type']),
                patient_id=str(row['patient_id']),
                start_time=float(row['start_time']),
                end_time=float(row['end_time'])
            ))

    return SimulationResult(
        patient_events=patient_events,
        nurse_tasks=nurse_tasks,
        equipment_usages=equipment_usages
    )
