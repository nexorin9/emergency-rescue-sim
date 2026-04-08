"""
报告生成模块
生成甘特图、瓶颈分析报告、多方案比对报告
"""

import plotly.graph_objects as go
from plotly.subplots import make_subplots
from typing import Optional, List, Dict, Any, Tuple
import os
from collections import defaultdict

from .models import (
    PatientEvent,
    NurseTask,
    EquipmentUsage,
    SimulationResult,
    EventType
)


class BottleneckAnalyzer:
    """
    瓶颈分析器
    分析仿真结果，识别瓶颈环节和资源，提供优化建议
    """

    def __init__(self):
        """初始化瓶颈分析器"""
        pass

    def calculate_wait_times(
        self,
        result: SimulationResult
    ) -> Dict[str, Dict[str, float]]:
        """
        计算各环节平均等待时间

        Args:
            result: 仿真结果对象

        Returns:
            字典，键为环节名称，值为包含mean/min/max的字典
        """
        # 按患者分组事件
        patient_events_map: Dict[str, List[PatientEvent]] = defaultdict(list)
        for event in result.patient_events:
            patient_events_map[event.patient_id].append(event)

        # 计算各环节等待时间
        wait_times: Dict[str, List[float]] = {
            '分诊': [],
            '处置': [],
            '检查': [],
            '转运': [],
            '总等待': []
        }

        for patient_id, events in patient_events_map.items():
            # 按开始时间排序
            sorted_events = sorted(events, key=lambda e: e.start_time)

            # 构建事件映射
            event_map: Dict[str, PatientEvent] = {}
            for e in sorted_events:
                event_map[e.event_type] = e

            # 计算各环节等待时间
            # 到达 → 分诊
            if '到达' in event_map and '分诊' in event_map:
                wait = event_map['分诊'].start_time - event_map['到达'].end_time
                wait_times['分诊'].append(max(0, wait))

            # 分诊 → 处置
            if '分诊' in event_map and '处置' in event_map:
                wait = event_map['处置'].start_time - event_map['分诊'].end_time
                wait_times['处置'].append(max(0, wait))

            # 处置 → 检查
            if '处置' in event_map and '检查' in event_map:
                wait = event_map['检查'].start_time - event_map['处置'].end_time
                wait_times['检查'].append(max(0, wait))

            # 检查 → 转运
            if '检查' in event_map and '转运' in event_map:
                wait = event_map['转运'].start_time - event_map['检查'].end_time
                wait_times['转运'].append(max(0, wait))

            # 总等待时间（到达 → 离院之间的等待）
            if '到达' in event_map and '离院' in event_map:
                total_wait = (
                    event_map['分诊'].start_time - event_map['到达'].end_time +
                    event_map['处置'].start_time - event_map['分诊'].end_time +
                    event_map.get('检查', event_map.get('转运', event_map['离院'])).start_time -
                    event_map['处置'].end_time +
                    (event_map['转运'].start_time - event_map['检查'].end_time
                     if '检查' in event_map and '转运' in event_map else 0)
                )
                wait_times['总等待'].append(max(0, total_wait))

        # 计算统计值
        stats: Dict[str, Dict[str, float]] = {}
        for stage, times in wait_times.items():
            if times:
                stats[stage] = {
                    'mean': sum(times) / len(times),
                    'min': min(times),
                    'max': max(times),
                    'count': len(times)
                }
            else:
                stats[stage] = {'mean': 0.0, 'min': 0.0, 'max': 0.0, 'count': 0}

        return stats

    def identify_bottleneck_resources(
        self,
        result: SimulationResult,
        utilization_threshold: float = 0.8
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        识别利用率超过阈值的瓶颈资源

        Args:
            result: 仿真结果对象
            utilization_threshold: 利用率阈值，默认0.8

        Returns:
            字典，键为资源类型，值为瓶颈资源列表
        """
        bottlenecks: Dict[str, List[Dict[str, Any]]] = {
            '护士': [],
            '设备': [],
            '床位': []
        }

        # 计算护士利用率
        nurse_utilization = self._calculate_nurse_utilization(result)
        for nurse_id, util in nurse_utilization.items():
            if util >= utilization_threshold:
                bottlenecks['护士'].append({
                    'resource_id': nurse_id,
                    'utilization': util,
                    'type': '护士'
                })

        # 计算设备利用率
        equipment_utilization = self._calculate_equipment_utilization(result)
        for equipment_id, util in equipment_utilization.items():
            if util >= utilization_threshold:
                bottlenecks['设备'].append({
                    'resource_id': equipment_id,
                    'utilization': util,
                    'type': '设备'
                })

        # 计算床位利用率
        bed_utilization = self._calculate_bed_utilization(result)
        for bed_id, util in bed_utilization.items():
            if util >= utilization_threshold:
                bottlenecks['床位'].append({
                    'resource_id': bed_id,
                    'utilization': util,
                    'type': '床位'
                })

        return bottlenecks

    def _calculate_nurse_utilization(
        self,
        result: SimulationResult
    ) -> Dict[str, float]:
        """计算各护士利用率"""
        if not result.nurse_tasks:
            return {}

        # 获取时间范围
        min_time = min(t.start_time for t in result.nurse_tasks)
        max_time = max(t.end_time for t in result.nurse_tasks)
        total_time = max_time - min_time if max_time > min_time else 1

        # 按护士分组
        nurse_tasks_map: Dict[str, List[NurseTask]] = defaultdict(list)
        for task in result.nurse_tasks:
            nurse_tasks_map[task.nurse_id].append(task)

        # 计算每个护士的利用率
        utilization: Dict[str, float] = {}
        for nurse_id, tasks in nurse_tasks_map.items():
            busy_time = sum(t.duration for t in tasks)
            utilization[nurse_id] = min(busy_time / total_time, 1.0)

        return utilization

    def _calculate_equipment_utilization(
        self,
        result: SimulationResult
    ) -> Dict[str, float]:
        """计算各设备利用率"""
        if not result.equipment_usages:
            return {}

        # 获取时间范围
        min_time = min(u.start_time for u in result.equipment_usages)
        max_time = max(u.end_time for u in result.equipment_usages)
        total_time = max_time - min_time if max_time > min_time else 1

        # 按设备分组
        equipment_map: Dict[str, List[EquipmentUsage]] = defaultdict(list)
        for usage in result.equipment_usages:
            equipment_map[usage.equipment_id].append(usage)

        # 计算每个设备的利用率
        utilization: Dict[str, float] = {}
        for equipment_id, usages in equipment_map.items():
            busy_time = sum(u.duration for u in usages)
            utilization[equipment_id] = min(busy_time / total_time, 1.0)

        return utilization

    def _calculate_bed_utilization(
        self,
        result: SimulationResult
    ) -> Dict[str, float]:
        """计算各床位利用率"""
        if not result.patient_events:
            return {}

        # 获取处置和检查事件的床位使用
        bed_events = [
            e for e in result.patient_events
            if e.event_type in ['处置', '检查'] and e.resource_id
        ]

        if not bed_events:
            return {}

        # 获取时间范围
        min_time = min(e.start_time for e in bed_events)
        max_time = max(e.end_time for e in bed_events)
        total_time = max_time - min_time if max_time > min_time else 1

        # 按床位分组
        bed_map: Dict[str, List[PatientEvent]] = defaultdict(list)
        for event in bed_events:
            bed_map[event.resource_id].append(event)

        # 计算每个床位的利用率
        utilization: Dict[str, float] = {}
        for bed_id, events in bed_map.items():
            busy_time = sum(e.duration for e in events)
            utilization[bed_id] = min(busy_time / total_time, 1.0)

        return utilization

    def calculate_utilization_over_time(
        self,
        result: SimulationResult,
        time_interval: float = 30.0
    ) -> Dict[str, Any]:
        """
        计算各资源在时间维度上的利用率（用于热力图）

        Args:
            result: 仿真结果对象
            time_interval: 时间区间大小（分钟），默认30分钟

        Returns:
            包含时间区间、资源利用率矩阵的字典
        """
        # 确定时间范围
        all_times = []
        for e in result.patient_events:
            all_times.extend([e.start_time, e.end_time])
        for t in result.nurse_tasks:
            all_times.extend([t.start_time, t.end_time])
        for u in result.equipment_usages:
            all_times.extend([u.start_time, u.end_time])

        if not all_times:
            return {'time_intervals': [], 'nurse_matrix': {}, 'equipment_matrix': {}}

        min_time = min(all_times)
        max_time = max(all_times)

        # 生成时间区间
        intervals = []
        current = min_time
        while current < max_time:
            intervals.append((current, current + time_interval))
            current += time_interval

        def calculate_resource_util_in_interval(resource_tasks, interval_start, interval_end):
            """计算某个资源在给定时间区间的占用时间"""
            total_busy = 0.0
            for task in resource_tasks:
                # 计算任务与区间的重叠部分
                overlap_start = max(task.start_time, interval_start)
                overlap_end = min(task.end_time, interval_end)
                if overlap_start < overlap_end:
                    total_busy += overlap_end - overlap_start
            return total_busy / time_interval if time_interval > 0 else 0

        # 构建护士时间利用率矩阵
        nurse_tasks_map: Dict[str, List[NurseTask]] = defaultdict(list)
        for task in result.nurse_tasks:
            nurse_tasks_map[task.nurse_id].append(task)

        nurse_matrix: Dict[str, List[float]] = {}
        for nurse_id, tasks in nurse_tasks_map.items():
            nurse_matrix[nurse_id] = []
            for interval_start, interval_end in intervals:
                util = calculate_resource_util_in_interval(tasks, interval_start, interval_end)
                nurse_matrix[nurse_id].append(min(util, 1.0))

        # 构建设备时间利用率矩阵
        equipment_tasks_map: Dict[str, List[EquipmentUsage]] = defaultdict(list)
        for usage in result.equipment_usages:
            equipment_tasks_map[usage.equipment_id].append(usage)

        equipment_matrix: Dict[str, List[float]] = {}
        for equipment_id, usages in equipment_tasks_map.items():
            equipment_matrix[equipment_id] = []
            for interval_start, interval_end in intervals:
                util = calculate_resource_util_in_interval(usages, interval_start, interval_end)
                equipment_matrix[equipment_id].append(min(util, 1.0))

        return {
            'time_intervals': intervals,
            'nurse_matrix': nurse_matrix,
            'equipment_matrix': equipment_matrix
        }

    def rank_bottlenecks(
        self,
        result: SimulationResult
    ) -> List[Dict[str, Any]]:
        """
        按等待时间降序排列瓶颈环节

        Args:
            result: 仿真结果对象

        Returns:
            按严重程度排序的瓶颈环节列表
        """
        wait_times = self.calculate_wait_times(result)

        # 排除总等待，只关注各环节
        stages = ['分诊', '处置', '检查', '转运']
        bottlenecks = []

        for stage in stages:
            if stage in wait_times and wait_times[stage]['count'] > 0:
                mean_wait = wait_times[stage]['mean']
                bottlenecks.append({
                    'stage': stage,
                    'mean_wait_time': mean_wait,
                    'max_wait_time': wait_times[stage]['max'],
                    'min_wait_time': wait_times[stage]['min'],
                    'patient_count': wait_times[stage]['count'],
                    'severity': self._calculate_severity(mean_wait)
                })

        # 按平均等待时间降序排列
        bottlenecks.sort(key=lambda x: x['mean_wait_time'], reverse=True)

        return bottlenecks

    def _calculate_severity(self, mean_wait_time: float) -> str:
        """根据平均等待时间计算严重程度"""
        if mean_wait_time > 30:
            return '严重'
        elif mean_wait_time > 15:
            return '中等'
        elif mean_wait_time > 5:
            return '轻微'
        else:
            return '正常'

    def generate_bottleneck_report(
        self,
        result: SimulationResult,
        output_path: Optional[str] = None
    ) -> str:
        """
        生成瓶颈分析文本报告（Markdown格式）

        Args:
            result: 仿真结果对象
            output_path: 可选，输出文件路径

        Returns:
            Markdown格式的报告字符串
        """
        # 计算各项指标
        wait_times = self.calculate_wait_times(result)
        bottlenecks = self.rank_bottlenecks(result)
        bottleneck_resources = self.identify_bottleneck_resources(result)

        # 获取资源利用率
        nurse_util = self._calculate_nurse_utilization(result)
        equipment_util = self._calculate_equipment_utilization(result)
        bed_util = self._calculate_bed_utilization(result)

        # 构建报告
        lines = [
            "# 急诊抢救室瓶颈分析报告",
            "",
            f"**仿真患者数**: {result.num_patients}",
            f"**涉及护士数**: {result.num_nurses}",
            f"**涉及设备数**: {result.num_equipment}",
            "",
            "---",
            "",
            "## 一、各环节等待时间统计",
            "",
            "| 环节 | 平均等待(分钟) | 最大等待 | 最小等待 | 患者数 | 严重程度 |",
            "|------|----------------|----------|----------|--------|----------|"
        ]

        for b in bottlenecks:
            lines.append(
                f"| {b['stage']} | {b['mean_wait_time']:.2f} | "
                f"{b['max_wait_time']:.2f} | {b['min_wait_time']:.2f} | "
                f"{b['patient_count']} | {b['severity']} |"
            )

        # 总体等待时间
        if '总等待' in wait_times:
            total = wait_times['总等待']
            lines.extend([
                "",
                f"**总平均等待时间**: {total['mean']:.2f} 分钟",
                f"**最长总等待时间**: {total['max']:.2f} 分钟"
            ])

        # 瓶颈资源
        lines.extend([
            "",
            "---",
            "",
            "## 二、瓶颈资源分析（利用率 ≥ 80%）",
            ""
        ])

        has_bottlenecks = any(bottleneck_resources[k] for k in bottleneck_resources)

        if not has_bottlenecks:
            lines.append("* 未发现利用率超过80%的瓶颈资源。*")
        else:
            for resource_type, resources in bottleneck_resources.items():
                if resources:
                    lines.append(f"### {resource_type}")
                    lines.append("")
                    lines.append("| 资源ID | 利用率 |")
                    lines.append("|--------|--------|")
                    for r in sorted(resources, key=lambda x: x['utilization'], reverse=True):
                        lines.append(
                            f"| {r['resource_id']} | {r['utilization']*100:.1f}% |"
                        )
                    lines.append("")

        # 资源平均利用率
        lines.extend([
            "",
            "---",
            "",
            "## 三、资源平均利用率",
            ""
        ])

        if nurse_util:
            avg_nurse = sum(nurse_util.values()) / len(nurse_util)
            lines.append(f"- **护士平均利用率**: {avg_nurse*100:.1f}%")

        if equipment_util:
            avg_equip = sum(equipment_util.values()) / len(equipment_util)
            lines.append(f"- **设备平均利用率**: {avg_equip*100:.1f}%")

        if bed_util:
            avg_bed = sum(bed_util.values()) / len(bed_util)
            lines.append(f"- **床位平均利用率**: {avg_bed*100:.1f}%")

        # 优化建议
        lines.extend([
            "",
            "---",
            "",
            "## 四、优化建议",
            ""
        ])

        suggestions = self._generate_suggestions(
            bottlenecks, bottleneck_resources,
            nurse_util, equipment_util, bed_util
        )
        lines.extend(suggestions)

        lines.extend([
            "",
            "---",
            "",
            "*报告生成时间: 由急诊抢救室多维度资源联动仿真系统自动生成*"
        ])

        report = "\n".join(lines)

        # 保存到文件
        if output_path:
            os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(report)

        return report

    def _generate_suggestions(
        self,
        bottlenecks: List[Dict[str, Any]],
        bottleneck_resources: Dict[str, List[Dict[str, Any]]],
        nurse_util: Dict[str, float],
        equipment_util: Dict[str, float],
        bed_util: Dict[str, float]
    ) -> List[str]:
        """生成优化建议"""
        suggestions = []

        # 基于环节瓶颈的建议
        if bottlenecks:
            worst = bottlenecks[0]
            if worst['severity'] in ['严重', '中等']:
                stage_suggestions = {
                    '分诊': '建议增加分诊护士数量，或优化分诊流程，减少分诊环节的等待时间。',
                    '处置': '建议增加处置床位或护士，或优化处置流程，减少患者在处置环节的等待。',
                    '检查': '建议增加检查设备或优化检查预约流程，减少设备等待时间。',
                    '转运': '建议优化转运流程，增加转运人员或设备，减少转运环节的等待。'
                }
                if worst['stage'] in stage_suggestions:
                    suggestions.append(f"1. **{worst['stage']}环节为最大瓶颈**：{stage_suggestions[worst['stage']]}")

        # 基于资源瓶颈的建议
        if bottleneck_resources['护士']:
            suggestions.append(
                f"2. **护士资源紧张**：当前有 {len(bottleneck_resources['护士'])} 名护士利用率超过80%，"
                "建议考虑增加护士人手或优化工作分配。"
            )

        if bottleneck_resources['设备']:
            suggestions.append(
                f"3. **设备资源紧张**：当前有 {len(bottleneck_resources['设备'])} 台设备利用率超过80%，"
                "建议考虑增加设备或优化设备调度。"
            )

        if bottleneck_resources['床位']:
            suggestions.append(
                f"4. **床位资源紧张**：当前有 {len(bottleneck_resources['床位'])} 个床位利用率超过80%，"
                "建议考虑增加床位或加快床位周转。"
            )

        # 基于平均利用率的建议
        if nurse_util:
            avg_nurse = sum(nurse_util.values()) / len(nurse_util)
            if avg_nurse > 0.7:
                suggestions.append(
                    f"5. **护士整体负荷较高**（平均{avg_nurse*100:.1f}%）："
                    "建议关注护士工作强度，适当增加人手或优化排班。"
                )

        if equipment_util:
            avg_equip = sum(equipment_util.values()) / len(equipment_util)
            if avg_equip > 0.7:
                suggestions.append(
                    f"6. **设备整体负荷较高**（平均{avg_equip*100:.1f}%）："
                    "建议关注设备使用效率，考虑增加设备或延长设备工作时间。"
                )

        if not suggestions:
            suggestions.append("* 当前资源配置较为合理，未发现明显瓶颈。*")

        return suggestions


class GanttChartGenerator:
    """
    甘特图生成器
    生成患者时间线、护士任务、设备使用的可视化甘特图
    """

    def __init__(self):
        """初始化甘特图生成器"""
        self.color_map = self._get_color_map()

    def _get_color_map(self) -> Dict[str, str]:
        """
        定义事件类型颜色映射

        Returns:
            事件类型到颜色的映射字典
        """
        return {
            EventType.ARRIVAL.value: "#4CAF50",      # 绿色-到达
            EventType.TRIAGE.value: "#2196F3",       # 蓝色-分诊
            EventType.TREATMENT.value: "#FF9800",    # 橙色-处置
            EventType.EXAMINATION.value: "#9C27B0",  # 紫色-检查
            EventType.TRANSFER.value: "#00BCD4",     # 青色-转运
            EventType.DISCHARGE.value: "#8BC34A",    # 浅绿-离院
        }

    def _get_event_type_str(self, event_type) -> str:
        """
        安全获取事件类型的字符串值

        处理两种情况：
        - event_type 是 EventType 枚举（直接运行引擎时）
        - event_type 是字符串（从 JSON 加载时）

        Args:
            event_type: 事件类型（枚举或字符串）

        Returns:
            事件类型的字符串值
        """
        if isinstance(event_type, EventType):
            return event_type.value
        return str(event_type)

    def generate_patient_gantt(
        self,
        result: SimulationResult,
        output_path: Optional[str] = None
    ) -> go.Figure:
        """
        生成患者时间线甘特图

        Args:
            result: 仿真结果对象
            output_path: 可选，输出文件路径（会自动根据扩展名选择格式）

        Returns:
            Plotly Figure 对象
        """
        # 按患者ID排序
        patient_events = sorted(
            result.patient_events,
            key=lambda e: (e.patient_id, e.start_time)
        )

        # 获取唯一患者列表
        patient_ids = sorted(set(e.patient_id for e in patient_events))

        # 创建甘特图
        fig = go.Figure()

        # 按患者绘制各事件
        for i, patient_id in enumerate(patient_ids):
            # 获取该患者的所有事件
            events = [e for e in patient_events if e.patient_id == patient_id]

            for event in events:
                event_type_str = self._get_event_type_str(event.event_type)
                color = self.color_map.get(event_type_str, "#999999")

                # 获取优先级标签
                priority_label = self._get_priority_label(event.priority)

                # 添加条形
                fig.add_trace(go.Bar(
                    x=[event.duration],
                    y=[patient_id],
                    base=event.start_time,
                    orientation='h',
                    marker_color=color,
                    text=f"{event_type_str}<br>{event.duration:.1f}min",
                    hoverinfo='text',
                    name=event_type_str,
                    showlegend=True
                ))

        # 计算时间范围
        if patient_events:
            min_time = min(e.start_time for e in patient_events)
            max_time = max(e.end_time for e in patient_events)
        else:
            min_time, max_time = 0, 100

        # 更新布局
        fig.update_layout(
            title={
                'text': '患者流转时间线甘特图',
                'font': {'size': 18}
            },
            xaxis_title='时间（分钟）',
            yaxis_title='患者ID',
            yaxis=dict(
                categoryorder='total ascending',
                tickfont={'size': 10}
            ),
            xaxis=dict(
                range=[min_time, max(max_time * 1.1, min_time + 10)],
                tickfont={'size': 10}
            ),
            legend=dict(
                title='事件类型',
                yanchor='top',
                y=0.99,
                xanchor='left',
                x=1.02
            ),
            barmode='overlay',
            height=max(400, len(patient_ids) * 25 + 150),
            margin=dict(r=150)
        )

        # 保存
        if output_path:
            self._save_figure(fig, output_path)

        return fig

    def _get_priority_label(self, priority: int) -> str:
        """获取优先级标签"""
        labels = {
            1: '危重',
            2: '急症',
            3: '常规',
            4: '轻症'
        }
        return labels.get(priority, '常规')

    def save_html(self, fig: go.Figure, output_path: str) -> None:
        """
        导出为交互式 HTML

        Args:
            fig: Plotly Figure 对象
            output_path: 输出 HTML 文件路径
        """
        # 确保目录存在
        os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
        fig.write_html(output_path, include_plotlyjs='cdn')

    def save_png(self, fig: go.Figure, output_path: str, width: int = 1400, height: int = 800) -> None:
        """
        导出为 PNG 图片

        Args:
            fig: Plotly Figure 对象
            output_path: 输出 PNG 文件路径
            width: 图片宽度（像素）
            height: 图片高度（像素）
        """
        # 确保目录存在
        os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
        fig.write_image(output_path, format='png', width=width, height=height)

    def generate_multi_dimensional_gantt(
        self,
        result: SimulationResult,
        output_path: Optional[str] = None
    ) -> go.Figure:
        """
        生成三维度并行甘特图（患者流转、护士工作量、设备占用）

        Args:
            result: 仿真结果对象
            output_path: 可选，输出文件路径

        Returns:
            Plotly Figure 对象（三个子图共享X轴时间轴）
        """
        # 创建三行子图，共享X轴
        fig = make_subplots(
            rows=3, cols=1,
            shared_xaxes=True,
            vertical_spacing=0.08,
            row_heights=[1, 1, 1],
            subplot_titles=('患者流转时间线', '护士工作量', '设备占用')
        )

        # 添加患者甘特图（使用现有的）
        self._generate_patient_gantt(result, fig, row=1)

        # 添加护士甘特图
        self._generate_nurse_gantt(result, fig, row=2)

        # 添加设备甘特图
        self._generate_equipment_gantt(result, fig, row=3)

        # 更新布局
        fig.update_layout(
            title={
                'text': '急诊抢救室多维度资源联动甘特图',
                'font': {'size': 20}
            },
            height=max(800, len(set(e.patient_id for e in result.patient_events)) * 15 +
                       len(set(t.nurse_id for t in result.nurse_tasks)) * 20 +
                       len(set(u.equipment_id for u in result.equipment_usages)) * 20 + 300),
            showlegend=True,
            legend=dict(
                title='事件类型',
                yanchor='top',
                y=0.99,
                xanchor='left',
                x=1.02
            )
        )

        # 保存
        if output_path:
            self._save_figure(fig, output_path)

        return fig

    def _generate_patient_gantt(
        self,
        result: SimulationResult,
        fig: go.Figure,
        row: int = 1
    ) -> None:
        """
        生成患者时间线甘特图子图

        Args:
            result: 仿真结果对象
            fig: 主图对象
            row: 子图行号
        """
        patient_events = sorted(
            result.patient_events,
            key=lambda e: (e.patient_id, e.start_time)
        )
        patient_ids = sorted(set(e.patient_id for e in patient_events))

        for patient_id in patient_ids:
            events = [e for e in patient_events if e.patient_id == patient_id]
            for event in events:
                event_type_str = self._get_event_type_str(event.event_type)
                color = self.color_map.get(event_type_str, "#999999")
                fig.add_trace(go.Bar(
                    x=[event.duration],
                    y=[patient_id],
                    base=event.start_time,
                    orientation='h',
                    marker_color=color,
                    text=f"{event_type_str}<br>{event.duration:.1f}min",
                    hoverinfo='text',
                    name=event_type_str,
                    showlegend=False
                ), row=row, col=1)

    def _generate_nurse_gantt(
        self,
        result: SimulationResult,
        fig: go.Figure,
        row: int = 2
    ) -> None:
        """
        生成护士工作量甘特图子图

        Args:
            result: 仿真结果对象
            fig: 主图对象
            row: 子图行号
        """
        nurse_colors = {
            '分诊': '#2196F3',
            '处置': '#FF9800',
            '护理': '#4CAF50',
            '转运': '#00BCD4',
            '其他': '#9E9E9E'
        }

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
                    showlegend=False
                ), row=row, col=1)

        # 更新Y轴标题
        fig.update_yaxes(title_text="护士", row=row, col=1)

    def _generate_equipment_gantt(
        self,
        result: SimulationResult,
        fig: go.Figure,
        row: int = 3
    ) -> None:
        """
        生成设备占用甘特图子图

        Args:
            result: 仿真结果对象
            fig: 主图对象
            row: 子图行号
        """
        equipment_colors = {
            '心电监护仪': '#E91E63',
            '呼吸机': '#9C27B0',
            '除颤仪': '#673AB7',
            '输液泵': '#3F51B5',
            '其他': '#607D8B'
        }

        equipment_usages = sorted(
            result.equipment_usages,
            key=lambda u: (u.equipment_id, u.start_time)
        )
        equipment_ids = sorted(set(u.equipment_id for u in equipment_usages))

        for equipment_id in equipment_ids:
            usages = [u for u in equipment_usages if u.equipment_id == equipment_id]
            for usage in usages:
                color = equipment_colors.get(usage.equipment_type, '#607D8B')
                fig.add_trace(go.Bar(
                    x=[usage.duration],
                    y=[equipment_id],
                    base=usage.start_time,
                    orientation='h',
                    marker_color=color,
                    text=f"{usage.equipment_type}<br>P{usage.patient_id}<br>{usage.duration:.1f}min",
                    hoverinfo='text',
                    name=usage.equipment_type,
                    showlegend=False
                ), row=row, col=1)

        # 更新Y轴标题
        fig.update_yaxes(title_text="设备", row=row, col=1)

    def save_multi_dimensional_html(
        self,
        fig: go.Figure,
        output_path: str
    ) -> None:
        """
        导出多维度甘特图为交互式 HTML

        Args:
            fig: Plotly Figure 对象
            output_path: 输出 HTML 文件路径
        """
        os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
        fig.write_html(output_path, include_plotlyjs='cdn')

    def generate_resource_utilization_chart(
        self,
        result: SimulationResult,
        output_path: Optional[str] = None
    ) -> go.Figure:
        """
        生成资源利用率折线图（各时刻床位/护士/设备利用率）

        Args:
            result: 仿真结果对象
            output_path: 可选，输出文件路径

        Returns:
            Plotly Figure 对象
        """
        # 计算时间范围
        all_times = []
        for e in result.patient_events:
            all_times.extend([e.start_time, e.end_time])
        for t in result.nurse_tasks:
            all_times.extend([t.start_time, t.end_time])
        for u in result.equipment_usages:
            all_times.extend([u.start_time, u.end_time])

        if not all_times:
            min_time, max_time = 0, 100
            time_points = list(range(0, 101, 10))
        else:
            min_time = min(all_times)
            max_time = max(all_times)
            # 生成时间点（每10分钟一个采样点）
            time_points = list(range(int(min_time), int(max_time) + 1, 10))

        # 获取资源数量
        num_nurses = len(set(t.nurse_id for t in result.nurse_tasks))
        num_equipment = len(set(u.equipment_id for u in result.equipment_usages))

        # 假设床位数从配置中获取或使用默认值
        num_beds = result.sim_params.get('num_beds', 5)

        # 计算各时刻利用率
        nurse_utilization = []
        equipment_utilization = []
        bed_utilization = []

        for t in time_points:
            # 护士利用率
            busy_nurses = sum(
                1 for task in result.nurse_tasks
                if task.start_time <= t < task.end_time
            )
            nurse_util = busy_nurses / num_nurses if num_nurses > 0 else 0
            nurse_utilization.append(nurse_util)

            # 设备利用率
            busy_equipment = sum(
                1 for usage in result.equipment_usages
                if usage.start_time <= t < usage.end_time
            )
            equip_util = busy_equipment / num_equipment if num_equipment > 0 else 0
            equipment_utilization.append(equip_util)

            # 床位利用率（通过患者事件估算）
            using_beds = sum(
                1 for event in result.patient_events
                if event.start_time <= t < event.end_time and
                event.event_type in ['处置', '检查']
            )
            bed_util = using_beds / num_beds if num_beds > 0 else 0
            bed_utilization.append(min(bed_util, 1.0))

        # 创建图表
        fig = go.Figure()

        fig.add_trace(go.Scatter(
            x=time_points,
            y=nurse_utilization,
            mode='lines+markers',
            name='护士利用率',
            line=dict(color='#2196F3', width=2),
            marker=dict(size=6)
        ))

        fig.add_trace(go.Scatter(
            x=time_points,
            y=equipment_utilization,
            mode='lines+markers',
            name='设备利用率',
            line=dict(color='#E91E63', width=2),
            marker=dict(size=6)
        ))

        fig.add_trace(go.Scatter(
            x=time_points,
            y=bed_utilization,
            mode='lines+markers',
            name='床位利用率',
            line=dict(color='#FF9800', width=2),
            marker=dict(size=6)
        ))

        # 添加80%阈值线
        fig.add_hline(
            y=0.8,
            line_dash="dash",
            line_color="red",
            annotation_text="瓶颈阈值 80%",
            annotation_position="bottom right"
        )

        fig.update_layout(
            title={
                'text': '资源利用率实时监控',
                'font': {'size': 18}
            },
            xaxis_title='时间（分钟）',
            yaxis_title='利用率',
            yaxis=dict(
                range=[0, 1.1],
                tickformat='.0%',
                tickfont={'size': 11}
            ),
            xaxis=dict(tickfont={'size': 11}),
            legend=dict(
                yanchor='top',
                y=0.99,
                xanchor='left',
                x=0.01
            ),
            height=400,
            margin=dict(l=60, r=40)
        )

        # 保存
        if output_path:
            self._save_figure(fig, output_path)

        return fig

    def save_resource_utilization_html(
        self,
        fig: go.Figure,
        output_path: str
    ) -> None:
        """
        导出资源利用率图为交互式 HTML

        Args:
            fig: Plotly Figure 对象
            output_path: 输出 HTML 文件路径
        """
        os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
        fig.write_html(output_path, include_plotlyjs='cdn')

    def _save_figure(self, fig: go.Figure, output_path: str) -> None:
        """
        根据文件扩展名自动选择格式保存图表

        Args:
            fig: Plotly Figure 对象
            output_path: 输出文件路径
        """
        ext = os.path.splitext(output_path)[1].lower()
        if ext == '.html':
            fig.write_html(output_path, include_plotlyjs='cdn')
        elif ext in ['.png', '.jpg', '.jpeg']:
            fig.write_image(output_path)
        else:
            # 默认保存为 HTML
            fig.write_html(output_path, include_plotlyjs='cdn')


class MultiScenarioComparator:
    """
    多方案比对器
    运行多个配置方案并比对关键指标
    """

    def __init__(self):
        """初始化多方案比对器"""
        self.bottleneck_analyzer = BottleneckAnalyzer()

    def run_multiple_scenarios(
        self,
        base_config: 'SimulationConfig',
        scenarios: List[Dict[str, Any]],
        n_runs_per_scenario: int = 3
    ) -> List[Dict[str, Any]]:
        """
        在多个配置方案上运行仿真

        Args:
            base_config: 基础配置（会被每个方案覆盖）
            scenarios: 方案列表，每个方案为字典（如 {'name': '方案1', 'num_beds': 5}）
            n_runs_per_scenario: 每个方案运行次数（取平均值）

        Returns:
            各方案的仿真结果列表
        """
        from .engine import run_simulation

        all_results = []

        for scenario in scenarios:
            scenario_name = scenario.get('name', f'方案{len(all_results)+1}')
            scenario_results = []

            # 创建该方案的配置
            config = self._create_scenario_config(base_config, scenario)

            for run_idx in range(n_runs_per_scenario):
                # 每个运行使用不同种子
                seed = scenario.get('random_seed', 42) + run_idx
                result = run_simulation(config, seed=seed)
                scenario_results.append(result)

            # 计算该方案的汇总统计
            summary = self._summarize_scenario_results(scenario_name, scenario_results, scenario)
            all_results.append({
                'scenario_name': scenario_name,
                'scenario_config': scenario,
                'results': scenario_results,
                'summary': summary
            })

        return all_results

    def _create_scenario_config(
        self,
        base_config: 'SimulationConfig',
        scenario: Dict[str, Any]
    ) -> 'SimulationConfig':
        """根据方案配置创建新的 SimulationConfig"""
        from copy import deepcopy
        from .config import ResourceConfig, ProcessTimeConfig, ArrivalConfig, SimulationConfig

        config = deepcopy(base_config)

        # 更新资源配置
        if 'num_beds' in scenario:
            config.resources.num_beds = scenario['num_beds']
        if 'num_nurses' in scenario:
            config.resources.num_nurses = scenario['num_nurses']
        if 'num_equipment' in scenario:
            config.resources.num_equipment = scenario['num_equipment']

        # 更新流程时间配置
        if 'triage_time_mean' in scenario:
            config.process_times.triage_time_mean = scenario['triage_time_mean']
        if 'treatment_time_mean' in scenario:
            config.process_times.treatment_time_mean = scenario['treatment_time_mean']
        if 'examination_time_mean' in scenario:
            config.process_times.examination_time_mean = scenario['examination_time_mean']
        if 'transfer_time_mean' in scenario:
            config.process_times.transfer_time_mean = scenario['transfer_time_mean']

        # 更新到达配置
        if 'arrival_rate' in scenario:
            config.arrival.arrival_rate = scenario['arrival_rate']

        # 更新患者数
        if 'n_patients' in scenario:
            config.n_patients = scenario['n_patients']

        return config

    def _summarize_scenario_results(
        self,
        scenario_name: str,
        results: List['SimulationResult'],
        scenario_config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """汇总多次运行的结果"""
        if not results:
            return {}

        # 计算平均资源利用率
        all_utilization = []
        for result in results:
            util = self.bottleneck_analyzer.calculate_wait_times(result)
            all_utilization.append(util)

        # 计算平均等待时间
        avg_wait_times = {
            '分诊': [],
            '处置': [],
            '检查': [],
            '转运': [],
            '总等待': []
        }

        for util in all_utilization:
            for stage in avg_wait_times:
                if stage in util and util[stage]['mean'] > 0:
                    avg_wait_times[stage].append(util[stage]['mean'])

        # 计算各方案的平均患者通过时间
        throughputs = []
        for result in results:
            throughput = self.bottleneck_analyzer.calculate_wait_times(result)
            if '总等待' in throughput:
                throughputs.append(throughput['总等待']['mean'])

        avg_throughput = sum(throughputs) / len(throughputs) if throughputs else 0

        # 计算平均总停留时间
        total_stay_times = []
        for result in results:
            patient_times = {}
            for event in result.patient_events:
                pid = event.patient_id
                if pid not in patient_times:
                    patient_times[pid] = {}
                patient_times[pid][event.event_type] = event

            stays = []
            for pid, events in patient_times.items():
                if '到达' in events and '离院' in events:
                    stay = events['离院'].end_time - events['到达'].start_time
                    stays.append(stay)
            if stays:
                total_stay_times.append(sum(stays) / len(stays))

        avg_total_stay = sum(total_stay_times) / len(total_stay_times) if total_stay_times else 0

        # 计算平均资源利用率
        nurse_utils = []
        equip_utils = []
        bed_utils = []
        for result in results:
            nurse_util = self.bottleneck_analyzer._calculate_nurse_utilization(result)
            equip_util = self.bottleneck_analyzer._calculate_equipment_utilization(result)
            bed_util = self.bottleneck_analyzer._calculate_bed_utilization(result)

            if nurse_util:
                nurse_utils.append(sum(nurse_util.values()) / len(nurse_util))
            if equip_util:
                equip_utils.append(sum(equip_util.values()) / len(equip_util))
            if bed_util:
                bed_utils.append(sum(bed_util.values()) / len(bed_util))

        return {
            'scenario_name': scenario_name,
            'config': scenario_config,
            'avg_wait_times': {
                stage: sum(times) / len(times) if times else 0
                for stage, times in avg_wait_times.items()
            },
            'avg_total_stay': avg_total_stay,
            'avg_patient_throughput': avg_throughput,
            'avg_nurse_utilization': sum(nurse_utils) / len(nurse_utils) if nurse_utils else 0,
            'avg_equipment_utilization': sum(equip_utils) / len(equip_utils) if equip_utils else 0,
            'avg_bed_utilization': sum(bed_utils) / len(bed_utils) if bed_utils else 0,
            'n_runs': len(results)
        }

    def generate_comparison_table(
        self,
        results: List[Dict[str, Any]],
        output_path: Optional[str] = None
    ) -> 'DataFrame':
        """
        生成各方案关键指标对比表格

        Args:
            results: run_multiple_scenarios 返回的结果列表
            output_path: 可选，输出文件路径（.csv 或 .xlsx）

        Returns:
            pandas DataFrame 对象
        """
        import pandas as pd

        rows = []
        for r in results:
            summary = r['summary']
            row = {
                '方案名称': summary.get('scenario_name', r['scenario_name']),
                '平均等待时间(分钟)': round(summary.get('avg_patient_throughput', 0), 2),
                '总停留时间(分钟)': round(summary.get('avg_total_stay', 0), 2),
                '护士利用率(%)': round(summary.get('avg_nurse_utilization', 0) * 100, 1),
                '设备利用率(%)': round(summary.get('avg_equipment_utilization', 0) * 100, 1),
                '床位利用率(%)': round(summary.get('avg_bed_utilization', 0) * 100, 1),
                '分诊等待(分钟)': round(summary.get('avg_wait_times', {}).get('分诊', 0), 2),
                '处置等待(分钟)': round(summary.get('avg_wait_times', {}).get('处置', 0), 2),
                '检查等待(分钟)': round(summary.get('avg_wait_times', {}).get('检查', 0), 2),
                '转运等待(分钟)': round(summary.get('avg_wait_times', {}).get('转运', 0), 2),
                '运行次数': summary.get('n_runs', 0)
            }
            rows.append(row)

        df = pd.DataFrame(rows)

        # 保存到文件
        if output_path:
            os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
            ext = os.path.splitext(output_path)[1].lower()
            if ext == '.csv':
                df.to_csv(output_path, index=False, encoding='utf-8-sig')
            elif ext in ['.xlsx', '.xls']:
                df.to_excel(output_path, index=False)
            else:
                df.to_csv(output_path, index=False, encoding='utf-8-sig')

        return df

    def generate_comparison_chart(
        self,
        results: List[Dict[str, Any]],
        output_path: Optional[str] = None
    ) -> go.Figure:
        """
        生成对比柱状图/折线图

        Args:
            results: run_multiple_scenarios 返回的结果列表
            output_path: 可选，输出文件路径

        Returns:
            Plotly Figure 对象
        """
        scenario_names = [r['summary'].get('scenario_name', r['scenario_name']) for r in results]

        # 提取关键指标
        wait_times = [r['summary'].get('avg_patient_throughput', 0) for r in results]
        nurse_utils = [r['summary'].get('avg_nurse_utilization', 0) * 100 for r in results]
        equipment_utils = [r['summary'].get('avg_equipment_utilization', 0) * 100 for r in results]
        bed_utils = [r['summary'].get('avg_bed_utilization', 0) * 100 for r in results]

        # 创建子图
        fig = make_subplots(
            rows=2, cols=2,
            subplot_titles=('平均等待时间(分钟)', '护士利用率(%)', '设备利用率(%)', '床位利用率(%)'),
            vertical_spacing=0.15,
            horizontal_spacing=0.12
        )

        # 等待时间柱状图
        fig.add_trace(
            go.Bar(
                x=scenario_names,
                y=wait_times,
                name='等待时间',
                marker_color='#FF5722',
                text=[f'{w:.1f}' for w in wait_times],
                textposition='outside'
            ),
            row=1, col=1
        )

        # 护士利用率柱状图
        fig.add_trace(
            go.Bar(
                x=scenario_names,
                y=nurse_utils,
                name='护士利用率',
                marker_color='#2196F3',
                text=[f'{u:.1f}%' for u in nurse_utils],
                textposition='outside'
            ),
            row=1, col=2
        )

        # 设备利用率柱状图
        fig.add_trace(
            go.Bar(
                x=scenario_names,
                y=equipment_utils,
                name='设备利用率',
                marker_color='#E91E63',
                text=[f'{u:.1f}%' for u in equipment_utils],
                textposition='outside'
            ),
            row=2, col=1
        )

        # 床位利用率柱状图
        fig.add_trace(
            go.Bar(
                x=scenario_names,
                y=bed_utils,
                name='床位利用率',
                marker_color='#FF9800',
                text=[f'{u:.1f}%' for u in bed_utils],
                textposition='outside'
            ),
            row=2, col=2
        )

        # 添加80%阈值线
        for row_idx in [1, 2]:
            for col_idx in [2]:
                fig.add_hline(
                    y=80,
                    line_dash="dash",
                    line_color="red",
                    annotation_text="瓶颈阈值 80%",
                    annotation_position="bottom right",
                    row=row_idx,
                    col=col_idx
                )

        fig.update_layout(
            title={'text': '多方案比对分析', 'font': {'size': 20}},
            height=600,
            showlegend=False
        )

        # 保存
        if output_path:
            self._save_comparison_figure(fig, output_path)

        return fig

    def recommend_best_scenario(
        self,
        results: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        基于加权得分推荐最优方案

        Args:
            results: run_multiple_scenarios 返回的结果列表

        Returns:
            推荐结果字典
        """
        if not results:
            return {'recommended': None, 'scores': {}}

        scores = {}
        weights = {
            'wait_time': 0.30,      # 等待时间权重（越低越好）
            'nurse_util': 0.20,     # 护士利用率权重（适中最好，太高不好）
            'equipment_util': 0.15, # 设备利用率权重
            'bed_util': 0.15,       # 床位利用率权重
            'total_stay': 0.20      # 总停留时间权重
        }

        for r in results:
            summary = r['summary']
            scenario_name = summary.get('scenario_name', r['scenario_name'])

            # 计算各项得分（归一化到0-100）
            wait_time = summary.get('avg_patient_throughput', 0)
            nurse_util = summary.get('avg_nurse_utilization', 0)
            equip_util = summary.get('avg_equipment_utilization', 0)
            bed_util = summary.get('avg_bed_utilization', 0)
            total_stay = summary.get('avg_total_stay', 0)

            # 收集所有方案的数值用于归一化
            all_scores = {scenario_name: {
                'wait_time': wait_time,
                'nurse_util': nurse_util,
                'equipment_util': equip_util,
                'bed_util': bed_util,
                'total_stay': total_stay
            }}

        # 重新收集所有方案的数据
        all_data = []
        for r in results:
            summary = r['summary']
            all_data.append({
                'name': summary.get('scenario_name', r['scenario_name']),
                'wait_time': summary.get('avg_patient_throughput', 0),
                'nurse_util': summary.get('avg_nurse_utilization', 0),
                'equipment_util': summary.get('avg_equipment_utilization', 0),
                'bed_util': summary.get('avg_bed_utilization', 0),
                'total_stay': summary.get('avg_total_stay', 0)
            })

        if not all_data:
            return {'recommended': None, 'scores': {}}

        # 计算归一化得分
        def normalize(values: List[float], lower_is_better: bool = True) -> List[float]:
            """归一化到0-100，lower_is_better表示越小越好"""
            min_val, max_val = min(values), max(values)
            if max_val == min_val:
                return [50.0] * len(values)
            if lower_is_better:
                return [(max_val - v) / (max_val - min_val) * 100 for v in values]
            else:
                # 适中最好（中间值100，两端线性递减）
                mid = (max_val + min_val) / 2
                return [100 - abs(v - mid) / (max_val - mid) * 100 if max_val != mid else 50 for v in values]

        wait_times = normalize([d['wait_time'] for d in all_data], lower_is_better=True)
        total_stays = normalize([d['total_stay'] for d in all_data], lower_is_better=True)
        nurse_utils = normalize([d['nurse_util'] for d in all_data], lower_is_better=False)
        equip_utils = normalize([d['equipment_util'] for d in all_data], lower_is_better=False)
        bed_utils = normalize([d['bed_util'] for d in all_data], lower_is_better=False)

        # 计算加权总分
        for i, d in enumerate(all_data):
            total_score = (
                wait_times[i] * weights['wait_time'] +
                nurse_utils[i] * weights['nurse_util'] +
                equip_utils[i] * weights['equipment_util'] +
                bed_utils[i] * weights['bed_util'] +
                total_stays[i] * weights['total_stay']
            )
            scores[d['name']] = {
                'total_score': round(total_score, 2),
                'wait_time_score': round(wait_times[i], 2),
                'nurse_util_score': round(nurse_utils[i], 2),
                'equipment_util_score': round(equip_utils[i], 2),
                'bed_util_score': round(bed_utils[i], 2),
                'total_stay_score': round(total_stays[i], 2),
                'raw_metrics': {
                    'wait_time': round(d['wait_time'], 2),
                    'nurse_util': round(d['nurse_util'] * 100, 1),
                    'equipment_util': round(d['equipment_util'] * 100, 1),
                    'bed_util': round(d['bed_util'] * 100, 1),
                    'total_stay': round(d['total_stay'], 2)
                }
            }

        # 找出最高分
        best_scenario = max(scores.items(), key=lambda x: x[1]['total_score'])

        return {
            'recommended': best_scenario[0],
            'recommended_score': best_scenario[1],
            'scores': scores
        }

    def save_comparison_report(
        self,
        results: List[Dict[str, Any]],
        output_path: str
    ) -> str:
        """
        导出完整比对报告（Markdown）

        Args:
            results: run_multiple_scenarios 返回的结果列表
            output_path: 输出文件路径

        Returns:
            Markdown 格式的报告字符串
        """
        import json

        # 生成推荐
        recommendation = self.recommend_best_scenario(results)

        # 构建报告
        lines = [
            "# 急诊抢救室多方案比对分析报告",
            "",
            f"**方案数量**: {len(results)}",
            f"**每方案运行次数**: {results[0]['summary'].get('n_runs', 0) if results else 0}",
            ""
        ]

        # 推荐方案
        lines.extend([
            "---",
            "",
            "## 一、最优方案推荐",
            ""
        ])

        if recommendation['recommended']:
            rec = recommendation['recommended_score']
            lines.extend([
                f"**推荐方案**: {recommendation['recommended']}",
                "",
                f"| 指标 | 得分 | 原始值 |",
                f"|------|------|--------|",
                f"| 综合得分 | {rec['total_score']} | - |",
                f"| 等待时间 | {rec['wait_time_score']} | {rec['raw_metrics']['wait_time']} 分钟 |",
                f"| 护士利用率 | {rec['nurse_util_score']} | {rec['raw_metrics']['nurse_util']}% |",
                f"| 设备利用率 | {rec['equipment_util_score']} | {rec['raw_metrics']['equipment_util']}% |",
                f"| 床位利用率 | {rec['bed_util_score']} | {rec['raw_metrics']['bed_util']}% |",
                f"| 总停留时间 | {rec['total_stay_score']} | {rec['raw_metrics']['total_stay']} 分钟 |",
                ""
            ])
        else:
            lines.append("* 未能生成推荐*")

        # 各方案评分
        lines.extend([
            "---",
            "",
            "## 二、各方案综合评分",
            "",
            "| 方案 | 综合得分 | 等待时间 | 护士利用率 | 设备利用率 | 床位利用率 | 总停留时间 |",
            "|------|----------|----------|-----------|-----------|-----------|-----------|"
        ])

        for name, scores in recommendation['scores'].items():
            raw = scores['raw_metrics']
            lines.append(
                f"| {name} | {scores['total_score']} | "
                f"{scores['wait_time_score']} | "
                f"{scores['nurse_util_score']} | "
                f"{scores['equipment_util_score']} | "
                f"{scores['bed_util_score']} | "
                f"{scores['total_stay_score']} |"
            )

        lines.append("")

        # 各方案详细配置
        lines.extend([
            "---",
            "",
            "## 三、各方案配置详情",
            ""
        ])

        for r in results:
            summary = r['summary']
            config = r['scenario_config']
            lines.append(f"### {summary.get('scenario_name', r['scenario_name'])}")
            lines.append("")

            # 提取关键配置
            lines.append(f"- **床位数**: {config.get('num_beds', '默认')}")
            lines.append(f"- **护士数**: {config.get('num_nurses', '默认')}")
            lines.append(f"- **设备配置**: {config.get('num_equipment', '默认')}")
            lines.append(f"- **到达率**: {config.get('arrival_rate', '默认')} 分钟/患者")
            lines.append(f"- **分诊时间**: {config.get('triage_time_mean', '默认')} 分钟")
            lines.append(f"- **处置时间**: {config.get('treatment_time_mean', '默认')} 分钟")
            lines.append("")

        # 原始指标对比表
        lines.extend([
            "---",
            "",
            "## 四、原始指标对比",
            ""
        ])

        df = self.generate_comparison_table(results)
        lines.append(df.to_markdown(index=False))
        lines.append("")

        lines.extend([
            "---",
            "",
            "*报告生成时间: 由急诊抢救室多维度资源联动仿真系统自动生成*"
        ])

        report = "\n".join(lines)

        # 保存到文件
        os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(report)

        return report

    def _save_comparison_figure(self, fig: go.Figure, output_path: str) -> None:
        """保存比对图表"""
        ext = os.path.splitext(output_path)[1].lower()
        if ext == '.html':
            fig.write_html(output_path, include_plotlyjs='cdn')
        elif ext in ['.png', '.jpg', '.jpeg']:
            fig.write_image(output_path)
        else:
            fig.write_html(output_path, include_plotlyjs='cdn')


class ExportManager:
    """
    数据导出管理器
    将仿真结果导出为 Excel、CSV、JSON 格式
    """

    def __init__(self):
        """初始化导出管理器"""
        self.bottleneck_analyzer = BottleneckAnalyzer()

    def export_patient_events_to_excel(
        self,
        result: SimulationResult,
        output_path: str
    ) -> None:
        """
        导出患者事件到 Excel（多 sheet：事件列表、汇总统计）

        Args:
            result: 仿真结果对象
            output_path: 输出 Excel 文件路径
        """
        import pandas as pd

        # Sheet 1: 事件列表
        events_data = []
        for e in result.patient_events:
            events_data.append({
                '患者ID': e.patient_id,
                '事件类型': e.event_type,
                '开始时间': round(e.start_time, 2),
                '结束时间': round(e.end_time, 2),
                '持续时间': round(e.duration, 2),
                '资源ID': e.resource_id or '',
                '优先级': e.priority
            })
        df_events = pd.DataFrame(events_data)

        # Sheet 2: 各环节统计
        wait_times = self.bottleneck_analyzer.calculate_wait_times(result)
        stats_data = []
        for stage, stats in wait_times.items():
            stats_data.append({
                '环节': stage,
                '平均等待(分钟)': round(stats['mean'], 2),
                '最小等待(分钟)': round(stats['min'], 2),
                '最大等待(分钟)': round(stats['max'], 2),
                '患者数': stats['count']
            })
        df_stats = pd.DataFrame(stats_data)

        # Sheet 3: 按患者汇总
        patient_summary = []
        patient_map = {}
        for e in result.patient_events:
            if e.patient_id not in patient_map:
                patient_map[e.patient_id] = {
                    '患者ID': e.patient_id,
                    '到达时间': None,
                    '分诊时间': None,
                    '处置时间': None,
                    '检查时间': None,
                    '转运时间': None,
                    '离院时间': None,
                    '优先级': e.priority
                }
            if e.event_type == '到达':
                patient_map[e.patient_id]['到达时间'] = round(e.end_time, 2)
            elif e.event_type == '分诊':
                patient_map[e.patient_id]['分诊时间'] = round(e.duration, 2)
            elif e.event_type == '处置':
                patient_map[e.patient_id]['处置时间'] = round(e.duration, 2)
            elif e.event_type == '检查':
                patient_map[e.patient_id]['检查时间'] = round(e.duration, 2)
            elif e.event_type == '转运':
                patient_map[e.patient_id]['转运时间'] = round(e.duration, 2)
            elif e.event_type == '离院':
                patient_map[e.patient_id]['离院时间'] = round(e.end_time, 2)

        for pid, data in patient_map.items():
            patient_summary.append(data)
        df_patient_summary = pd.DataFrame(patient_summary)

        # 写入 Excel（多 sheet）
        os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
        with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
            df_events.to_excel(writer, sheet_name='事件列表', index=False)
            df_stats.to_excel(writer, sheet_name='环节统计', index=False)
            df_patient_summary.to_excel(writer, sheet_name='患者汇总', index=False)

    def export_nurse_tasks_to_excel(
        self,
        result: SimulationResult,
        output_path: str
    ) -> None:
        """
        导出护士任务到 Excel

        Args:
            result: 仿真结果对象
            output_path: 输出 Excel 文件路径
        """
        import pandas as pd

        # Sheet 1: 任务列表
        tasks_data = []
        for t in result.nurse_tasks:
            tasks_data.append({
                '护士ID': t.nurse_id,
                '任务类型': t.task_type,
                '患者ID': t.patient_id,
                '开始时间': round(t.start_time, 2),
                '结束时间': round(t.end_time, 2),
                '持续时间': round(t.duration, 2),
                '患者优先级': t.priority
            })
        df_tasks = pd.DataFrame(tasks_data)

        # Sheet 2: 护士工作量统计
        nurse_summary = []
        nurse_map = {}
        for t in result.nurse_tasks:
            if t.nurse_id not in nurse_map:
                nurse_map[t.nurse_id] = {
                    '护士ID': t.nurse_id,
                    '总任务数': 0,
                    '总工作时间': 0,
                    '分诊任务': 0,
                    '处置任务': 0,
                    '护理任务': 0,
                    '转运任务': 0
                }
            nurse_map[t.nurse_id]['总任务数'] += 1
            nurse_map[t.nurse_id]['总工作时间'] += t.duration
            if t.task_type == '分诊':
                nurse_map[t.nurse_id]['分诊任务'] += 1
            elif t.task_type in ['处置', '护理']:
                nurse_map[t.nurse_id]['处置任务'] += 1
            elif t.task_type == '转运':
                nurse_map[t.nurse_id]['转运任务'] += 1

        for nid, data in nurse_map.items():
            data['平均任务时长'] = round(data['总工作时间'] / data['总任务数'], 2)
            nurse_summary.append(data)
        df_nurse_summary = pd.DataFrame(nurse_summary)

        # 写入 Excel
        os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
        with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
            df_tasks.to_excel(writer, sheet_name='任务列表', index=False)
            df_nurse_summary.to_excel(writer, sheet_name='护士工作量', index=False)

    def export_equipment_usage_to_excel(
        self,
        result: SimulationResult,
        output_path: str
    ) -> None:
        """
        导出设备使用到 Excel

        Args:
            result: 仿真结果对象
            output_path: 输出 Excel 文件路径
        """
        import pandas as pd

        # Sheet 1: 使用记录列表
        usage_data = []
        for u in result.equipment_usages:
            usage_data.append({
                '设备ID': u.equipment_id,
                '设备类型': u.equipment_type,
                '患者ID': u.patient_id,
                '开始时间': round(u.start_time, 2),
                '结束时间': round(u.end_time, 2),
                '持续时间': round(u.duration, 2)
            })
        df_usage = pd.DataFrame(usage_data)

        # Sheet 2: 设备使用统计
        equip_summary = []
        equip_map = {}
        for u in result.equipment_usages:
            if u.equipment_id not in equip_map:
                equip_map[u.equipment_id] = {
                    '设备ID': u.equipment_id,
                    '设备类型': u.equipment_type,
                    '使用次数': 0,
                    '总使用时间': 0
                }
            equip_map[u.equipment_id]['使用次数'] += 1
            equip_map[u.equipment_id]['总使用时间'] += u.duration

        for eid, data in equip_map.items():
            data['平均使用时长'] = round(data['总使用时间'] / data['使用次数'], 2)
            equip_summary.append(data)
        df_equip_summary = pd.DataFrame(equip_summary)

        # 写入 Excel
        os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
        with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
            df_usage.to_excel(writer, sheet_name='使用记录', index=False)
            df_equip_summary.to_excel(writer, sheet_name='设备统计', index=False)

    def export_all_to_csv(
        self,
        result: SimulationResult,
        output_dir: str
    ) -> None:
        """
        导出所有数据到 CSV

        Args:
            result: 仿真结果对象
            output_dir: 输出目录路径
        """
        import pandas as pd

        os.makedirs(output_dir, exist_ok=True)

        # 导出患者事件
        events_data = []
        for e in result.patient_events:
            events_data.append({
                '患者ID': e.patient_id,
                '事件类型': e.event_type,
                '开始时间': round(e.start_time, 2),
                '结束时间': round(e.end_time, 2),
                '持续时间': round(e.duration, 2),
                '资源ID': e.resource_id or '',
                '优先级': e.priority
            })
        df_events = pd.DataFrame(events_data)
        df_events.to_csv(
            os.path.join(output_dir, 'patient_events.csv'),
            index=False,
            encoding='utf-8-sig'
        )

        # 导出护士任务
        tasks_data = []
        for t in result.nurse_tasks:
            tasks_data.append({
                '护士ID': t.nurse_id,
                '任务类型': t.task_type,
                '患者ID': t.patient_id,
                '开始时间': round(t.start_time, 2),
                '结束时间': round(t.end_time, 2),
                '持续时间': round(t.duration, 2),
                '患者优先级': t.priority
            })
        df_tasks = pd.DataFrame(tasks_data)
        df_tasks.to_csv(
            os.path.join(output_dir, 'nurse_tasks.csv'),
            index=False,
            encoding='utf-8-sig'
        )

        # 导出设备使用
        usage_data = []
        for u in result.equipment_usages:
            usage_data.append({
                '设备ID': u.equipment_id,
                '设备类型': u.equipment_type,
                '患者ID': u.patient_id,
                '开始时间': round(u.start_time, 2),
                '结束时间': round(u.end_time, 2),
                '持续时间': round(u.duration, 2)
            })
        df_usage = pd.DataFrame(usage_data)
        df_usage.to_csv(
            os.path.join(output_dir, 'equipment_usage.csv'),
            index=False,
            encoding='utf-8-sig'
        )

    def export_summary_to_json(
        self,
        result: SimulationResult,
        output_path: str
    ) -> None:
        """
        导出汇总统计到 JSON

        Args:
            result: 仿真结果对象
            output_path: 输出 JSON 文件路径
        """
        import json

        # 计算各项统计
        wait_times = self.bottleneck_analyzer.calculate_wait_times(result)
        bottlenecks = self.bottleneck_analyzer.rank_bottlenecks(result)
        bottleneck_resources = self.bottleneck_analyzer.identify_bottleneck_resources(result)

        # 计算资源利用率
        nurse_util = self.bottleneck_analyzer._calculate_nurse_utilization(result)
        equipment_util = self.bottleneck_analyzer._calculate_equipment_utilization(result)
        bed_util = self.bottleneck_analyzer._calculate_bed_utilization(result)

        # 计算患者流转统计
        patient_ids = set(e.patient_id for e in result.patient_events)
        patient_throughput = {}
        for pid in patient_ids:
            events = [e for e in result.patient_events if e.patient_id == pid]
            if events:
                arrival = min(e.start_time for e in events if e.event_type == '到达')
                discharge = max(e.end_time for e in events if e.event_type == '离院')
                patient_throughput[pid] = {
                    'arrival_time': round(arrival, 2),
                    'discharge_time': round(discharge, 2),
                    'total_stay': round(discharge - arrival, 2)
                }

        # 构建汇总对象
        summary = {
            'simulation_info': {
                'num_patients': result.num_patients,
                'num_nurses': result.num_nurses,
                'num_equipment': result.num_equipment,
                'sim_params': result.sim_params
            },
            'wait_times': {
                stage: {
                    'mean': round(stats['mean'], 2),
                    'min': round(stats['min'], 2),
                    'max': round(stats['max'], 2),
                    'count': stats['count']
                }
                for stage, stats in wait_times.items()
            },
            'bottlenecks': bottlenecks,
            'bottleneck_resources': bottleneck_resources,
            'resource_utilization': {
                'nurses': {nid: round(util, 4) for nid, util in nurse_util.items()},
                'equipment': {eid: round(util, 4) for eid, util in equipment_util.items()},
                'beds': {bid: round(util, 4) for bid, util in bed_util.items()}
            },
            'patient_throughput': patient_throughput,
            'total_events': len(result.patient_events),
            'total_nurse_tasks': len(result.nurse_tasks),
            'total_equipment_usages': len(result.equipment_usages)
        }

        # 写入 JSON
        os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)


class LLMSummarizer:
    """
    LLM文字总结器（可选边缘组件）
    调用LLM API生成瓶颈分析的自然语言摘要，适用于不熟悉图表的人员
    当API不可用时，优雅降级为结构化文本摘要
    """

    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None):
        """
        初始化LLM summarizer

        Args:
            api_key: API密钥，如不提供则使用环境变量 ANTHROPIC_API_KEY
            base_url: API基础URL，如不提供则使用默认值
        """
        self.api_key = api_key or os.environ.get('ANTHROPIC_API_KEY', '')
        self.base_url = base_url or os.environ.get(
            'LLM_API_BASE_URL',
            'https://api.anthropic.com/v1/messages'
        )
        self.model = os.environ.get('LLM_MODEL', 'claude-sonnet-4-20250514')
        self._available = bool(self.api_key)

    def _call_llm(self, prompt: str, max_tokens: int = 1024) -> Optional[str]:
        """
        调用LLM API

        Args:
            prompt: 提示词
            max_tokens: 最大生成的token数

        Returns:
            LLM返回的文本，失败时返回None
        """
        if not self._available:
            return None

        try:
            import json
            import urllib.request
            import urllib.error

            headers = {
                'Content-Type': 'application/json',
                'x-api-key': self.api_key,
                'anthropic-version': '2023-06-01',
                'anthropic-dangerous-direct-browser-access': 'true'
            }

            data = {
                'model': self.model,
                'max_tokens': max_tokens,
                'messages': [
                    {'role': 'user', 'content': prompt}
                ]
            }

            req = urllib.request.Request(
                self.base_url,
                data=json.dumps(data).encode('utf-8'),
                headers=headers,
                method='POST'
            )

            with urllib.request.urlopen(req, timeout=30) as response:
                result = json.loads(response.read().decode('utf-8'))
                return result.get('content', [{}])[0].get('text', '')

        except Exception:
            return None

    def _build_bottleneck_prompt(self, result: 'SimulationResult') -> str:
        """构建瓶颈分析的LLM提示词"""
        bottleneck_analyzer = BottleneckAnalyzer()
        wait_times = bottleneck_analyzer.calculate_wait_times(result)
        bottlenecks = bottleneck_analyzer.rank_bottlenecks(result)
        bottleneck_resources = bottleneck_analyzer.identify_bottleneck_resources(result)

        # 计算资源平均利用率
        nurse_util = bottleneck_analyzer._calculate_nurse_utilization(result)
        equipment_util = bottleneck_analyzer._calculate_equipment_utilization(result)
        bed_util = bottleneck_analyzer._calculate_bed_utilization(result)

        avg_nurse = sum(nurse_util.values()) / len(nurse_util) if nurse_util else 0
        avg_equip = sum(equipment_util.values()) / len(equipment_util) if equipment_util else 0
        avg_bed = sum(bed_util.values()) / len(bed_util) if bed_util else 0

        # 构建瓶颈描述
        bottleneck_stages = [b['stage'] for b in bottlenecks[:3]] if bottlenecks else ['无明显瓶颈']
        bottleneck_resources_list = []
        if bottleneck_resources['护士']:
            bottleneck_resources_list.append(f"{len(bottleneck_resources['护士'])}名护士")
        if bottleneck_resources['设备']:
            bottleneck_resources_list.append(f"{len(bottleneck_resources['设备'])}台设备")
        if bottleneck_resources['床位']:
            bottleneck_resources_list.append(f"{len(bottleneck_resources['床位'])}个床位")

        prompt = f"""你是一个急诊抢救室运营分析助手。请根据以下仿真数据，用简洁易懂的语言向急诊科护士长或门诊办汇报分析结果。

【仿真概况】
- 仿真患者数：{result.num_patients}
- 护士平均利用率：{avg_nurse*100:.1f}%
- 设备平均利用率：{avg_equip*100:.1f}%
- 床位平均利用率：{avg_bed*100:.1f}%

【各环节等待时间】
"""
        for stage in ['分诊', '处置', '检查', '转运']:
            if stage in wait_times and wait_times[stage]['count'] > 0:
                stats = wait_times[stage]
                prompt += f"- {stage}：平均{stats['mean']:.1f}分钟（范围{stats['min']:.1f}-{stats['max']:.1f}分钟）\n"

        prompt += f"""
【瓶颈环节排序】（按等待时间从高到低）
"""
        for i, b in enumerate(bottlenecks[:3], 1):
            prompt += f"{i}. {b['stage']}：平均等待{b['mean_wait_time']:.1f}分钟，严重程度：{b['severity']}\n"

        if bottleneck_resources_list:
            prompt += f"\n【瓶颈资源】利用率超过80%的资源包括：{', '.join(bottleneck_resources_list)}\n"

        prompt += """
【汇报要求】
1. 用200字以内概括最关键的发现（1-2个核心问题）
2. 用通俗语言解释，不使用专业术语
3. 提出1-2条具体可操作的优化建议
4. 结尾用一句温暖的话鼓励团队

请用中文回复。
"""
        return prompt

    def _build_comparison_prompt(self, results: List[Dict[str, Any]]) -> str:
        """构建多方案比对的LLM提示词"""
        if not results:
            return "没有可比较的方案数据。"

        comparator = MultiScenarioComparator()
        recommendation = comparator.recommend_best_scenario(results)

        prompt = f"""你是一个急诊抢救室资源配置顾问。请对比以下多个方案的分析结果，用简洁易懂的语言给出推荐建议。

【方案数量】：{len(results)}
【各方案关键指标】：
"""
        for r in results:
            summary = r['summary']
            name = summary.get('scenario_name', r['scenario_name'])
            config = r['scenario_config']
            prompt += f"""
方案：{name}
- 床位：{config.get('num_beds', '?')}个，护士：{config.get('num_nurses', '?')}人
- 设备配置：心电监护仪{config.get('num_equipment', {}).get('心电监护仪', '?')}台、呼吸机{config.get('num_equipment', {}).get('呼吸机', '?')}台
- 平均等待时间：{summary.get('avg_patient_throughput', 0):.1f}分钟
- 护士利用率：{summary.get('avg_nurse_utilization', 0)*100:.1f}%
- 床位利用率：{summary.get('avg_bed_utilization', 0)*100:.1f}%
"""

        if recommendation['recommended']:
            rec_score = recommendation['recommended_score']
            prompt += f"""
【系统推荐】：{recommendation['recommended']}（综合得分{rec_score['total_score']:.1f}/100）
"""

        prompt += """
【汇报要求】
1. 推荐最优方案，并说明理由（50字以内）
2. 对比各方案优劣，用通俗语言解释
3. 给出最终推荐及具体理由

请用中文回复。
"""
        return prompt

    def summarize_bottleneck_report(self, result: 'SimulationResult') -> str:
        """
        生成瓶颈报告的文字摘要

        Args:
            result: 仿真结果对象

        Returns:
            自然语言文字摘要，API不可用时返回结构化文本摘要
        """
        # 尝试调用LLM
        if self._available:
            prompt = self._build_bottleneck_prompt(result)
            llm_response = self._call_llm(prompt, max_tokens=512)
            if llm_response:
                return llm_response

        # 降级为结构化文本摘要
        return self._generate_structured_bottleneck_summary(result)

    def _generate_structured_bottleneck_summary(self, result: 'SimulationResult') -> str:
        """生成结构化文本摘要（当LLM不可用时）"""
        bottleneck_analyzer = BottleneckAnalyzer()
        wait_times = bottleneck_analyzer.calculate_wait_times(result)
        bottlenecks = bottleneck_analyzer.rank_bottlenecks(result)
        bottleneck_resources = bottleneck_analyzer.identify_bottleneck_resources(result)

        # 计算资源平均利用率
        nurse_util = bottleneck_analyzer._calculate_nurse_utilization(result)
        equipment_util = bottleneck_analyzer._calculate_equipment_utilization(result)
        bed_util = bottleneck_analyzer._calculate_bed_utilization(result)

        avg_nurse = sum(nurse_util.values()) / len(nurse_util) if nurse_util else 0
        avg_equip = sum(equipment_util.values()) / len(equipment_util) if equipment_util else 0
        avg_bed = sum(bed_util.values()) / len(bed_util) if bed_util else 0

        lines = ["📊 **急诊抢救室仿真分析摘要**\n"]

        # 核心发现
        if bottlenecks and bottlenecks[0]['mean_wait_time'] > 5:
            worst = bottlenecks[0]
            lines.append(f"🔴 **主要瓶颈**：{worst['stage']}环节，平均等待 **{worst['mean_wait_time']:.1f} 分钟**")
        else:
            lines.append("✅ 各环节运行平稳，未发现严重瓶颈")

        # 资源利用率
        lines.append(f"\n📈 资源平均利用率：")
        lines.append(f"   • 护士：{avg_nurse*100:.1f}% {'⚠️ 负荷较高' if avg_nurse >= 0.7 else ''}")
        lines.append(f"   • 设备：{avg_equip*100:.1f}%")
        lines.append(f"   • 床位：{avg_bed*100:.1f}%")

        # 瓶颈资源
        if any(bottleneck_resources.values()):
            lines.append(f"\n⚠️ 利用率超过80%的资源：")
            for res_type, resources in bottleneck_resources.items():
                if resources:
                    res_names = [r['resource_id'] for r in resources[:3]]
                    lines.append(f"   • {res_type}：{', '.join(res_names)}")
        else:
            lines.append(f"\n✅ 资源配置合理，无明显瓶颈资源")

        # 优化建议
        lines.append(f"\n💡 **优化建议**：")
        if bottlenecks and bottlenecks[0]['severity'] in ['严重', '中等']:
            stage = bottlenecks[0]['stage']
            suggestions = {
                '分诊': '增加分诊护士或优化分诊流程',
                '处置': '增加处置床位或护士',
                '检查': '增加检查设备或优化预约流程',
                '转运': '增加转运人员或设备'
            }
            lines.append(f"   {suggestions.get(stage, '建议优化该环节流程')}")
        else:
            lines.append("   当前资源配置可继续沿用")

        lines.append(f"\n---\n*本摘要由仿真系统自动生成*")

        return "\n".join(lines)

    def summarize_comparison(self, results: List[Dict[str, Any]]) -> str:
        """
        生成多方案比对的文字摘要

        Args:
            results: 多方案比对结果

        Returns:
            自然语言文字摘要，API不可用时返回结构化文本摘要
        """
        # 尝试调用LLM
        if self._available:
            prompt = self._build_comparison_prompt(results)
            llm_response = self._call_llm(prompt, max_tokens=512)
            if llm_response:
                return llm_response

        # 降级为结构化文本摘要
        return self._generate_structured_comparison_summary(results)

    def _generate_structured_comparison_summary(self, results: List[Dict[str, Any]]) -> str:
        """生成结构化文本摘要（当LLM不可用时）"""
        if not results:
            return "暂无方案数据可比较。"

        comparator = MultiScenarioComparator()
        recommendation = comparator.recommend_best_scenario(results)

        lines = ["📊 **多方案比对分析摘要**\n"]

        # 找出最优和最差方案
        scenario_stats = []
        for r in results:
            summary = r['summary']
            name = summary.get('scenario_name', r['scenario_name'])
            score_info = recommendation['scores'].get(name, {})
            total_score = score_info.get('total_score', 0)
            wait_time = summary.get('avg_patient_throughput', 0)
            scenario_stats.append({
                'name': name,
                'score': total_score,
                'wait_time': wait_time,
                'summary': summary
            })

        scenario_stats.sort(key=lambda x: x['score'], reverse=True)

        # 显示排名
        lines.append("**方案排名**（按综合得分）：\n")
        for i, s in enumerate(scenario_stats, 1):
            medal = ["🥇", "🥈", "🥉"][i-1] if i <= 3 else f"{i}."
            lines.append(f"{medal} **{s['name']}**（得分：{s['score']:.1f}，等待：{s['wait_time']:.1f}分钟）")

        # 推荐方案
        if recommendation['recommended']:
            lines.append(f"\n🏆 **推荐方案**：{recommendation['recommended']}")
            rec_score = recommendation['recommended_score']
            raw = rec_score['raw_metrics']

            # 推荐理由
            reasons = []
            if rec_score['wait_time_score'] >= 70:
                reasons.append("等待时间较短")
            if rec_score['nurse_util_score'] >= 70:
                reasons.append("护士工作量适中")
            if rec_score['bed_util_score'] >= 70:
                reasons.append("床位利用合理")

            if reasons:
                lines.append(f"推荐理由：{'；'.join(reasons)}")

        lines.append(f"\n---\n*本摘要由仿真系统自动生成*")

        return "\n".join(lines)
