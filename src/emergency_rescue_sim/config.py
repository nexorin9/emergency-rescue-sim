"""
仿真参数配置模块
定义急诊抢救室仿真的各类配置参数
"""

import os
import sys
import logging
from dataclasses import dataclass, field
from typing import Optional, Dict, Callable
from logging.handlers import RotatingFileHandler
from functools import wraps
import yaml


@dataclass
class ResourceConfig:
    """资源配置"""
    num_beds: int = 3  # 抢救室床位数
    num_nurses: int = 5  # 护士人数
    num_equipment: Dict[str, int] = field(default_factory=lambda: {
        "心电监护仪": 4,
        "呼吸机": 2,
        "除颤仪": 2,
        "输液泵": 6
    })  # 设备数量（按类型）


@dataclass
class ProcessTimeConfig:
    """各环节时间分布配置（分钟）"""
    # 分诊
    triage_time_mean: float = 5.0
    triage_time_std: float = 1.5
    # 处置
    treatment_time_mean: float = 30.0
    treatment_time_std: float = 10.0
    # 检查
    examination_time_mean: float = 20.0
    examination_time_std: float = 5.0
    # 转运
    transfer_time_mean: float = 10.0
    transfer_time_std: float = 3.0


@dataclass
class ArrivalConfig:
    """患者到达配置"""
    arrival_rate: float = 2.0  # 平均到达间隔（分钟）
    priority_distribution: Dict[int, float] = field(default_factory=lambda: {
        1: 0.1,  # 危重
        2: 0.2,  # 急症
        3: 0.4,  # 常规
        4: 0.3   # 轻症
    })  # 优先级分布


@dataclass
class SimulationConfig:
    """完整仿真配置"""
    resources: ResourceConfig = field(default_factory=ResourceConfig)
    process_times: ProcessTimeConfig = field(default_factory=ProcessTimeConfig)
    arrival: ArrivalConfig = field(default_factory=ArrivalConfig)
    n_patients: int = 50  # 仿真患者数量
    random_seed: Optional[int] = 42  # 随机种子
    warm_up_time: float = 0.0  # 预热时间（分钟）
    max_simulation_time: float = 480.0  # 最大仿真时间（分钟）


def load_config(yaml_path: str) -> SimulationConfig:
    """
    从 YAML 文件加载仿真配置

    Args:
        yaml_path: YAML 配置文件路径

    Returns:
        SimulationConfig 对象
    """
    if not os.path.exists(yaml_path):
        raise FileNotFoundError(f"配置文件不存在: {yaml_path}")

    with open(yaml_path, 'r', encoding='utf-8') as f:
        data = yaml.safe_load(f)

    if data is None:
        return SimulationConfig()

    # 构建资源配置
    resources_data = data.get('resources', {})
    resources = ResourceConfig(
        num_beds=resources_data.get('num_beds', 3),
        num_nurses=resources_data.get('num_nurses', 5),
        num_equipment=resources_data.get('num_equipment', {
            "心电监护仪": 4,
            "呼吸机": 2,
            "除颤仪": 2,
            "输液泵": 6
        })
    )

    # 构建各环节时间配置
    process_data = data.get('process_times', {})
    process_times = ProcessTimeConfig(
        triage_time_mean=process_data.get('triage_time_mean', 5.0),
        triage_time_std=process_data.get('triage_time_std', 1.5),
        treatment_time_mean=process_data.get('treatment_time_mean', 30.0),
        treatment_time_std=process_data.get('treatment_time_std', 10.0),
        examination_time_mean=process_data.get('examination_time_mean', 20.0),
        examination_time_std=process_data.get('examination_time_std', 5.0),
        transfer_time_mean=process_data.get('transfer_time_mean', 10.0),
        transfer_time_std=process_data.get('transfer_time_std', 3.0)
    )

    # 构建到达配置
    arrival_data = data.get('arrival', {})
    arrival = ArrivalConfig(
        arrival_rate=arrival_data.get('arrival_rate', 2.0),
        priority_distribution=arrival_data.get('priority_distribution', {
            1: 0.1,
            2: 0.2,
            3: 0.4,
            4: 0.3
        })
    )

    # 构建完整仿真配置
    config = SimulationConfig(
        resources=resources,
        process_times=process_times,
        arrival=arrival,
        n_patients=data.get('n_patients', 50),
        random_seed=data.get('random_seed', 42),
        warm_up_time=data.get('warm_up_time', 0.0),
        max_simulation_time=data.get('max_simulation_time', 480.0)
    )

    return config


def save_config(config: SimulationConfig, yaml_path: str) -> None:
    """
    将仿真配置保存为 YAML 文件

    Args:
        config: SimulationConfig 对象
        yaml_path: 输出文件路径
    """
    data = {
        'resources': {
            'num_beds': config.resources.num_beds,
            'num_nurses': config.resources.num_nurses,
            'num_equipment': config.resources.num_equipment
        },
        'process_times': {
            'triage_time_mean': config.process_times.triage_time_mean,
            'triage_time_std': config.process_times.triage_time_std,
            'treatment_time_mean': config.process_times.treatment_time_mean,
            'treatment_time_std': config.process_times.treatment_time_std,
            'examination_time_mean': config.process_times.examination_time_mean,
            'examination_time_std': config.process_times.examination_time_std,
            'transfer_time_mean': config.process_times.transfer_time_mean,
            'transfer_time_std': config.process_times.transfer_time_std
        },
        'arrival': {
            'arrival_rate': config.arrival.arrival_rate,
            'priority_distribution': config.arrival.priority_distribution
        },
        'n_patients': config.n_patients,
        'random_seed': config.random_seed,
        'warm_up_time': config.warm_up_time,
        'max_simulation_time': config.max_simulation_time
    }

    with open(yaml_path, 'w', encoding='utf-8') as f:
        yaml.dump(data, f, allow_unicode=True, default_flow_style=False)


def get_default_config() -> SimulationConfig:
    """获取默认仿真配置"""
    return SimulationConfig()


# 全局日志器名称
LOGGER_NAME = "emergency_rescue_sim"

# 模块级日志器缓存
_loggers = {}


def setup_logging(
    log_level: str = "INFO",
    log_file: Optional[str] = None,
    max_bytes: int = 10 * 1024 * 1024,  # 10MB
    backup_count: int = 5
) -> logging.Logger:
    """
    配置日志记录器，同时输出到 stdout 和文件

    Args:
        log_level: 日志级别（DEBUG/INFO/WARNING/ERROR/CRITICAL）
        log_file: 日志文件路径（如果为 None，则只输出到 stdout）
        max_bytes: 单个日志文件最大字节数（用于轮转）
        backup_count: 保留的备份文件数量

    Returns:
        配置好的 logger 对象
    """
    # 如果已存在同名logger，直接返回
    if LOGGER_NAME in _loggers:
        return _loggers[LOGGER_NAME]

    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))

    # 避免重复添加 handler
    if logger.handlers:
        return logger

    # 设置日志格式
    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

    # Console handler（输出到 stdout）
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.DEBUG)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)

    # File handler（输出到文件，支持轮转）
    if log_file is not None:
        # 确保日志目录存在
        log_dir = os.path.dirname(log_file)
        if log_dir and not os.path.exists(log_dir):
            os.makedirs(log_dir, exist_ok=True)

        # 使用 RotatingFileHandler 实现日志轮转
        file_handler = RotatingFileHandler(
            filename=log_file,
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding="utf-8"
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    _loggers[LOGGER_NAME] = logger
    return logger


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """
    获取日志记录器

    Args:
        name: 子模块名称（如果为 None，则返回主 logger）

    Returns:
        logger 对象
    """
    if name:
        return logging.getLogger(f"{LOGGER_NAME}.{name}")
    return logging.getLogger(LOGGER_NAME)


def handle_errors(func: Callable) -> Callable:
    """
    全局异常捕获装饰器

    用法:
        @handle_errors
        def my_function():
            ...
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        logger = get_logger(func.__module__)
        try:
            return func(*args, **kwargs)
        except FileNotFoundError as e:
            logger.error(f"文件未找到: {e}", exc_info=True)
            raise
        except PermissionError as e:
            logger.error(f"权限错误: {e}", exc_info=True)
            raise
        except ValueError as e:
            logger.error(f"数值错误: {e}", exc_info=True)
            raise
        except Exception as e:
            logger.error(f"执行 {func.__name__} 时发生未知错误: {e}", exc_info=True)
            raise
    return wrapper
