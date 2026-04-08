"""
数据模型模块
定义急诊抢救室仿真的核心数据模型
"""

from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from enum import Enum


class EventType(Enum):
    """事件类型枚举"""
    ARRIVAL = "到达"
    TRIAGE = "分诊"
    TREATMENT = "处置"
    EXAMINATION = "检查"
    TRANSFER = "转运"
    DISCHARGE = "离院"


class Priority(Enum):
    """患者优先级枚举"""
    CRITICAL = 1  # 危重
    URGENT = 2    # 急症
    NORMAL = 3   # 常规
    MINOR = 4    # 轻症


@dataclass
class PatientEvent:
    """
    患者事件记录

    Attributes:
        patient_id: 患者唯一标识
        event_type: 事件类型（到达/分诊/处置/检查/转运/离院）
        start_time: 事件开始时间（仿真时间，单位：分钟）
        end_time: 事件结束时间（仿真时间，单位：分钟）
        resource_id: 占用的资源ID（如护士ID、床位ID、设备ID）
        priority: 患者优先级（1-4）
    """
    patient_id: str
    event_type: str
    start_time: float
    end_time: float
    resource_id: Optional[str] = None
    priority: int = 3

    @property
    def duration(self) -> float:
        """计算事件持续时间"""
        return self.end_time - self.start_time

    @property
    def wait_time(self) -> float:
        """计算等待时间（供子类重写）"""
        return 0.0


@dataclass
class NurseTask:
    """
    护士任务记录

    Attributes:
        nurse_id: 护士唯一标识
        task_type: 任务类型（分诊/处置/护理/转运等）
        patient_id: 关联的患者ID
        start_time: 任务开始时间
        end_time: 任务结束时间
        priority: 患者优先级
    """
    nurse_id: str
    task_type: str
    patient_id: str
    start_time: float
    end_time: float
    priority: int = 3

    @property
    def duration(self) -> float:
        """计算任务持续时间"""
        return self.end_time - self.start_time


@dataclass
class EquipmentUsage:
    """
    设备使用记录

    Attributes:
        equipment_id: 设备唯一标识
        equipment_type: 设备类型（心电监护仪/呼吸机/除颤仪/输液泵等）
        patient_id: 关联的患者ID
        start_time: 使用开始时间
        end_time: 使用结束时间
    """
    equipment_id: str
    equipment_type: str
    patient_id: str
    start_time: float
    end_time: float

    @property
    def duration(self) -> float:
        """计算使用持续时间"""
        return self.end_time - self.start_time


@dataclass
class SimulationResult:
    """
    仿真结果容器

    Attributes:
        patient_events: 所有患者事件记录列表
        nurse_tasks: 所有护士任务记录列表
        equipment_usages: 所有设备使用记录列表
        sim_params: 仿真参数快照（用于结果回溯）
    """
    patient_events: List[PatientEvent] = field(default_factory=list)
    nurse_tasks: List[NurseTask] = field(default_factory=list)
    equipment_usages: List[EquipmentUsage] = field(default_factory=list)
    sim_params: Dict[str, Any] = field(default_factory=dict)

    def add_patient_event(self, event: PatientEvent) -> None:
        """添加患者事件"""
        self.patient_events.append(event)

    def add_nurse_task(self, task: NurseTask) -> None:
        """添加护士任务"""
        self.nurse_tasks.append(task)

    def add_equipment_usage(self, usage: EquipmentUsage) -> None:
        """添加设备使用记录"""
        self.equipment_usages.append(usage)

    @property
    def num_patients(self) -> int:
        """获取仿真患者总数"""
        return len(set(e.patient_id for e in self.patient_events))

    @property
    def num_nurses(self) -> int:
        """获取涉及的护士总数"""
        return len(set(t.nurse_id for t in self.nurse_tasks))

    @property
    def num_equipment(self) -> int:
        """获取涉及的设备总数"""
        return len(set(u.equipment_id for u in self.equipment_usages))
