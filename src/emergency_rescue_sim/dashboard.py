"""
Streamlit Web仪表盘模块
急诊抢救室多维度资源联动仿真系统的Web界面
"""

import streamlit as st
from typing import Optional, Dict, Any
import plotly.graph_objects as go

from .config import SimulationConfig, ResourceConfig, ProcessTimeConfig, ArrivalConfig, get_default_config
from .engine import run_simulation
from .reports import GanttChartGenerator, BottleneckAnalyzer, MultiScenarioComparator, ExportManager, LLMSummarizer
from .data_loader import SyntheticDataGenerator


def run_dashboard():
    """
    启动Streamlit仪表盘的主入口函数
    """
    st.set_page_config(
        page_title="急诊抢救室多维度仿真系统",
        page_icon="🏥",
        layout="wide",
        initial_sidebar_state="expanded"
    )

    # 初始化session state
    _initialize_session_state()

    # 侧边栏配置
    config = render_sidebar()

    # 主页面
    st.title("🏥 急诊抢救室多维度仿真系统")
    st.markdown("---")

    # 检查是否有仿真结果
    if 'simulation_result' not in st.session_state or st.session_state.simulation_result is None:
        # 显示欢迎页面和运行仿真的提示
        _render_welcome_page(config)
    else:
        result = st.session_state.simulation_result
        # 根据当前页面状态渲染不同页面
        current_page = st.session_state.get('page', 'overview')
        if current_page == 'gantt':
            render_gantt_page(result)
        elif current_page == 'bottleneck':
            render_bottleneck_page(result)
        elif current_page == 'comparison':
            render_comparison_page()
        elif current_page == 'export':
            render_export_page(result)
        elif current_page == 'import':
            render_data_import_page()
        else:
            render_overview(result)


def _initialize_session_state():
    """初始化session state中的配置参数"""
    if 'config' not in st.session_state:
        st.session_state.config = get_default_config()

    if 'simulation_result' not in st.session_state:
        st.session_state.simulation_result = None

    if 'last_config' not in st.session_state:
        st.session_state.last_config = None


def render_sidebar() -> SimulationConfig:
    """
    渲染侧边栏配置面板

    Returns:
        SimulationConfig对象
    """
    with st.sidebar:
        st.header("⚙️ 仿真配置")

        # 资源配置
        st.subheader("📋 资源配置")
        num_beds = st.number_input(
            "抢救室床位数",
            min_value=1,
            max_value=20,
            value=st.session_state.config.resources.num_beds,
            step=1,
            help="急诊抢救室的床位数量"
        )

        num_nurses = st.number_input(
            "护士人数",
            min_value=1,
            max_value=30,
            value=st.session_state.config.resources.num_nurses,
            step=1,
            help="急诊抢救室的护士数量"
        )

        # 设备配置
        st.markdown("**设备数量**")
        equipment_col1, equipment_col2 = st.columns(2)
        with equipment_col1:
            num_heart_monitor = st.number_input(
                "心电监护仪",
                min_value=1,
                max_value=20,
                value=st.session_state.config.resources.num_equipment.get("心电监护仪", 4),
                step=1
            )
            num_ventilator = st.number_input(
                "呼吸机",
                min_value=1,
                max_value=10,
                value=st.session_state.config.resources.num_equipment.get("呼吸机", 2),
                step=1
            )
        with equipment_col2:
            num_defibrillator = st.number_input(
                "除颤仪",
                min_value=1,
                max_value=10,
                value=st.session_state.config.resources.num_equipment.get("除颤仪", 2),
                step=1
            )
            num_infusion_pump = st.number_input(
                "输液泵",
                min_value=1,
                max_value=20,
                value=st.session_state.config.resources.num_equipment.get("输液泵", 6),
                step=1
            )

        # 仿真参数
        st.subheader("⏱️ 仿真参数")
        n_patients = st.number_input(
            "仿真患者数",
            min_value=5,
            max_value=500,
            value=st.session_state.config.n_patients,
            step=5,
            help="仿真中生成的模拟患者数量"
        )

        arrival_rate = st.slider(
            "平均到达间隔（分钟）",
            min_value=0.5,
            max_value=10.0,
            value=st.session_state.config.arrival.arrival_rate,
            step=0.5,
            help="患者到达的平均时间间隔"
        )

        # 时间分布
        st.subheader("📊 各环节时间分布")
        time_col1, time_col2 = st.columns(2)
        with time_col1:
            triage_time = st.number_input(
                "分诊时间（分钟）",
                min_value=1.0,
                max_value=30.0,
                value=st.session_state.config.process_times.triage_time_mean,
                step=1.0,
                help="平均分诊时间"
            )
            treatment_time = st.number_input(
                "处置时间（分钟）",
                min_value=5.0,
                max_value=120.0,
                value=st.session_state.config.process_times.treatment_time_mean,
                step=5.0,
                help="平均处置时间"
            )
        with time_col2:
            exam_time = st.number_input(
                "检查时间（分钟）",
                min_value=3.0,
                max_value=60.0,
                value=st.session_state.config.process_times.examination_time_mean,
                step=3.0,
                help="平均检查时间"
            )
            transfer_time = st.number_input(
                "转运时间（分钟）",
                min_value=2.0,
                max_value=30.0,
                value=st.session_state.config.process_times.transfer_time_mean,
                step=2.0,
                help="平均转运时间"
            )

        # 随机种子
        st.subheader("🎲 随机种子")
        use_random_seed = st.checkbox(
            "使用随机种子",
            value=st.session_state.config.random_seed is not None,
            help="勾选后每次运行使用相同种子，结果可复现"
        )
        random_seed = 42
        if use_random_seed:
            random_seed = st.number_input(
                "种子值",
                min_value=1,
                max_value=9999,
                value=st.session_state.config.random_seed or 42,
                step=1
            )

        st.markdown("---")

        # 运行仿真按钮
        if st.button("🚀 运行仿真", type="primary", use_container_width=True):
            # 构建配置
            config = _build_config(
                num_beds=num_beds,
                num_nurses=num_nurses,
                num_equipment={
                    "心电监护仪": num_heart_monitor,
                    "呼吸机": num_ventilator,
                    "除颤仪": num_defibrillator,
                    "输液泵": num_infusion_pump
                },
                n_patients=n_patients,
                arrival_rate=arrival_rate,
                triage_time=triage_time,
                treatment_time=treatment_time,
                exam_time=exam_time,
                transfer_time=transfer_time,
                random_seed=random_seed if use_random_seed else None
            )

            with st.spinner("仿真运行中..."):
                result = run_simulation(config)
                st.session_state.simulation_result = result
                st.session_state.config = config
                st.session_state.last_config = config

            st.success("仿真完成！")
            st.rerun()

        # 清空结果按钮
        if st.button("🗑️ 清空结果", use_container_width=True):
            st.session_state.simulation_result = None
            st.rerun()

        st.markdown("---")
        st.caption("急诊抢救室多维度资源联动仿真系统 v1.0")

    # 返回当前配置
    return st.session_state.config


def _build_config(
    num_beds: int,
    num_nurses: int,
    num_equipment: Dict[str, int],
    n_patients: int,
    arrival_rate: float,
    triage_time: float,
    treatment_time: float,
    exam_time: float,
    transfer_time: float,
    random_seed: Optional[int]
) -> SimulationConfig:
    """构建仿真配置对象"""
    return SimulationConfig(
        resources=ResourceConfig(
            num_beds=num_beds,
            num_nurses=num_nurses,
            num_equipment=num_equipment
        ),
        process_times=ProcessTimeConfig(
            triage_time_mean=triage_time,
            treatment_time_mean=treatment_time,
            examination_time_mean=exam_time,
            transfer_time_mean=transfer_time
        ),
        arrival=ArrivalConfig(
            arrival_rate=arrival_rate
        ),
        n_patients=n_patients,
        random_seed=random_seed
    )


def render_overview(result) -> None:
    """
    渲染概览页面

    Args:
        result: SimulationResult对象
    """
    # 计算关键指标
    bottleneck_analyzer = BottleneckAnalyzer()
    wait_times = bottleneck_analyzer.calculate_wait_times(result)
    bottlenecks = bottleneck_analyzer.rank_bottlenecks(result)
    utilization = bottleneck_analyzer.identify_bottleneck_resources(result, utilization_threshold=0.8)

    # 计算总事件数
    total_events = len(result.patient_events)
    total_nurses = result.num_nurses
    total_equipment = result.num_equipment

    # 计算总停留时间
    total_stay_mean = wait_times.get('总等待', {}).get('mean', 0) + sum([
        wait_times.get('分诊', {}).get('mean', 0),
        wait_times.get('处置', {}).get('mean', 0),
        wait_times.get('检查', {}).get('mean', 0),
        wait_times.get('转运', {}).get('mean', 0)
    ])

    # 关键指标卡片
    st.subheader("📈 关键指标概览")
    metric_col1, metric_col2, metric_col3, metric_col4 = st.columns(4)

    with metric_col1:
        st.metric(
            label="仿真患者数",
            value=result.num_patients,
            delta=f"总事件: {total_events}"
        )

    with metric_col2:
        st.metric(
            label="平均总停留时间",
            value=f"{total_stay_mean:.1f} min",
            delta=f"等待: {wait_times.get('总等待', {}).get('mean', 0):.1f} min"
        )

    with metric_col3:
        bottleneck_stage = bottlenecks[0]['stage'] if bottlenecks else "无"
        st.metric(
            label="最大瓶颈环节",
            value=bottleneck_stage,
            delta=f"等待: {bottlenecks[0]['mean_wait_time']:.1f} min" if bottlenecks else "正常"
        )

    with metric_col4:
        # 计算总体资源利用率
        nurse_util = bottleneck_analyzer._calculate_nurse_utilization(result)
        avg_nurse_util = sum(nurse_util.values()) / len(nurse_util) if nurse_util else 0
        st.metric(
            label="护士平均利用率",
            value=f"{avg_nurse_util * 100:.1f}%",
            delta="⚠️ 瓶颈" if avg_nurse_util >= 0.8 else "正常"
        )

    st.markdown("---")

    # 各环节等待时间
    st.subheader("⏳ 各环节等待时间")
    if wait_times:
        wait_col1, wait_col2, wait_col3, wait_col4 = st.columns(4)
        stages = ['分诊', '处置', '检查', '转运']
        cols = [wait_col1, wait_col2, wait_col3, wait_col4]

        for i, stage in enumerate(stages):
            if stage in wait_times:
                stats = wait_times[stage]
                with cols[i]:
                    st.metric(
                        label=f"{stage}平均",
                        value=f"{stats['mean']:.1f} min",
                        delta=f"范围: {stats['min']:.1f}-{stats['max']:.1f} min"
                    )

    st.markdown("---")

    # 资源利用率详情
    st.subheader("📊 资源利用率详情")

    utilization_col1, utilization_col2 = st.columns(2)

    with utilization_col1:
        st.markdown("**👩‍⚕️ 护士利用率**")
        if nurse_util:
            nurse_df_data = [
                {"护士ID": nid, "利用率": f"{util * 100:.1f}%", "状态": "⚠️ 瓶颈" if util >= 0.8 else "正常"}
                for nid, util in sorted(nurse_util.items())
            ]
            st.dataframe(nurse_df_data, use_container_width=True, hide_index=True)
        else:
            st.info("暂无护士数据")

    with utilization_col2:
        st.markdown("**🔧 设备利用率**")
        equip_util = bottleneck_analyzer._calculate_equipment_utilization(result)
        if equip_util:
            equip_df_data = [
                {"设备ID": eid, "利用率": f"{util * 100:.1f}%", "状态": "⚠️ 瓶颈" if util >= 0.8 else "正常"}
                for eid, util in sorted(equip_util.items())
            ]
            st.dataframe(equip_df_data, use_container_width=True, hide_index=True)
        else:
            st.info("暂无设备数据")

    st.markdown("---")

    # 瓶颈分析摘要
    st.subheader("🔍 瓶颈分析摘要")
    if bottlenecks and bottlenecks[0]['mean_wait_time'] > 0:
        col1, col2 = st.columns(2)

        with col1:
            st.markdown("**瓶颈环节排序**")
            bottleneck_data = [
                {"环节": b['stage'], "平均等待(min)": f"{b['mean_wait_time']:.1f}", "严重程度": b['severity']}
                for b in bottlenecks
            ]
            st.dataframe(bottleneck_data, use_container_width=True, hide_index=True)

        with col2:
            st.markdown("**瓶颈资源（≥80%）**")
            bottleneck_resources = utilization
            if any(bottleneck_resources.values()):
                resource_data = []
                for res_type, resources in bottleneck_resources.items():
                    if resources:
                        for r in resources:
                            resource_data.append({
                                "类型": res_type,
                                "资源ID": r['resource_id'],
                                "利用率": f"{r['utilization'] * 100:.1f}%"
                            })
                if resource_data:
                    st.dataframe(resource_data, use_container_width=True, hide_index=True)
                else:
                    st.success("未发现明显瓶颈资源")
            else:
                st.success("未发现利用率超过80%的资源")

    # 操作按钮
    st.markdown("---")
    action_col1, action_col2, action_col3, action_col4, action_col5 = st.columns(5)

    with action_col1:
        if st.button("📊 甘特图", use_container_width=True):
            st.session_state.page = "gantt"
            st.rerun()

    with action_col2:
        if st.button("🔍 瓶颈分析", use_container_width=True):
            st.session_state.page = "bottleneck"
            st.rerun()

    with action_col3:
        if st.button("📁 多方案比对", use_container_width=True):
            st.session_state.page = "comparison"
            st.rerun()

    with action_col4:
        if st.button("📥 导出数据", use_container_width=True):
            st.session_state.page = "export"
            st.rerun()

    with action_col5:
        if st.button("📂 数据导入", use_container_width=True):
            st.session_state.page = "import"
            st.rerun()


def render_gantt_page(result) -> None:
    """
    渲染甘特图页面

    Args:
        result: SimulationResult对象
    """
    st.subheader("📊 甘特图可视化")

    # 返回按钮
    if st.button("← 返回概览"):
        st.session_state.page = "overview"
        st.rerun()

    # 初始化甘特图生成器
    gantt_generator = GanttChartGenerator()

    # 维度选择
    dimension_options = {
        "患者时间线": "patient",
        "护士任务": "nurse",
        "设备使用": "equipment",
        "三维度叠加": "multi"
    }
    selected_dimension = st.selectbox(
        "选择甘特图维度",
        options=list(dimension_options.keys()),
        index=3,  # 默认三维度叠加
        help="选择要显示的甘特图维度"
    )
    dimension_key = dimension_options[selected_dimension]

    # 计算时间范围用于滑块
    all_times = []
    for e in result.patient_events:
        all_times.extend([e.start_time, e.end_time])
    for t in result.nurse_tasks:
        all_times.extend([t.start_time, t.end_time])
    for u in result.equipment_usages:
        all_times.extend([u.start_time, u.end_time])

    if all_times:
        min_time = int(min(all_times))
        max_time = int(max(all_times))
    else:
        min_time, max_time = 0, 500

    # 时间范围滑块
    st.markdown("**时间范围筛选**")
    time_range = st.slider(
        "选择时间范围（分钟）",
        min_value=min_time,
        max_value=max_time,
        value=(min_time, max_time),
        help="筛选特定时间段内的甘特图数据"
    )
    start_time, end_time = time_range

    # 过滤数据
    filtered_result = _filter_result_by_time(result, start_time, end_time)

    # 生成甘特图
    if dimension_key == "patient":
        fig = gantt_generator.generate_patient_gantt(filtered_result)
    elif dimension_key == "nurse":
        fig = _generate_nurse_only_gantt(result, filtered_result)
    elif dimension_key == "equipment":
        fig = _generate_equipment_only_gantt(result, filtered_result)
    else:
        fig = gantt_generator.generate_multi_dimensional_gantt(filtered_result)

    # 显示甘特图
    st.plotly_chart(fig, use_container_width=True)

    # 导出按钮
    st.markdown("---")
    st.markdown("**导出甘特图**")

    export_col1, export_col2 = st.columns(2)

    with export_col1:
        # 导出HTML
        html_buffer = _fig_to_html_buffer(fig)
        if html_buffer:
            st.download_button(
                label="📥 下载 HTML",
                data=html_buffer,
                file_name=f"gantt_{dimension_key}_{selected_dimension}.html",
                mime="text/html",
                use_container_width=True
            )

    with export_col2:
        # 导出PNG（使用临时文件）
        try:
            import tempfile
            import os
            with tempfile.NamedTemporaryFile(suffix='.png', delete=False) as tmp:
                tmp_path = tmp.name
            gantt_generator._save_figure(fig, tmp_path)
            with open(tmp_path, 'rb') as f:
                png_data = f.read()
            os.unlink(tmp_path)
            st.download_button(
                label="📷 下载 PNG",
                data=png_data,
                file_name=f"gantt_{dimension_key}_{selected_dimension}.png",
                mime="image/png",
                use_container_width=True
            )
        except Exception as e:
            st.info(f"PNG导出需要 kaleido 依赖: {str(e)}")

    # 图例说明
    st.markdown("---")
    st.markdown("**图例说明**")
    legend_col1, legend_col2, legend_col3 = st.columns(3)

    with legend_col1:
        st.markdown("**患者事件**")
        st.markdown("🟢 到达 | 🔵 分诊 | 🟠 处置 | 🟣 检查 | 🔘 转运 | 🟢 离院")

    with legend_col2:
        st.markdown("**护士任务**")
        st.markdown("🔵 分诊 | 🟠 处置 | 🟢 护理 | 🔘 转运 | ⬜ 其他")

    with legend_col3:
        st.markdown("**设备类型**")
        st.markdown("🩷 心电监护仪 | 🟣 呼吸机 | 🟪 除颤仪 | 🔵 输液泵 | ⬜ 其他")


def _filter_result_by_time(result, start_time: float, end_time: float):
    """根据时间范围过滤仿真结果"""
    from .models import SimulationResult

    # 过滤患者事件
    filtered_events = [
        e for e in result.patient_events
        if e.start_time >= start_time and e.end_time <= end_time
    ]

    # 过滤护士任务
    filtered_tasks = [
        t for t in result.nurse_tasks
        if t.start_time >= start_time and t.end_time <= end_time
    ]

    # 过滤设备使用
    filtered_usages = [
        u for u in result.equipment_usages
        if u.start_time >= start_time and u.end_time <= end_time
    ]

    # 创建新的结果对象
    filtered_result = SimulationResult(
        patient_events=filtered_events,
        nurse_tasks=filtered_tasks,
        equipment_usages=filtered_usages,
        num_patients=result.num_patients,
        num_nurses=result.num_nurses,
        num_equipment=result.num_equipment,
        sim_params=result.sim_params
    )

    return filtered_result


def _generate_nurse_only_gantt(result, filtered_result) -> go.Figure:
    """生成仅显示护士任务的甘特图"""
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots

    fig = make_subplots(
        rows=1, cols=1,
        subplot_titles=('护士工作量甘特图',)
    )

    nurse_colors = {
        '分诊': '#2196F3',
        '处置': '#FF9800',
        '护理': '#4CAF50',
        '转运': '#00BCD4',
        '其他': '#9E9E9E'
    }

    nurse_tasks = sorted(
        filtered_result.nurse_tasks,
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

    fig.update_layout(
        title={'text': '护士工作量甘特图', 'font': {'size': 18}},
        xaxis_title='时间（分钟）',
        yaxis_title='护士',
        height=max(400, len(nurse_ids) * 30 + 150),
        showlegend=True,
        legend=dict(
            title='任务类型',
            yanchor='top',
            y=0.99,
            xanchor='left',
            x=1.02
        )
    )

    return fig


def _generate_equipment_only_gantt(result, filtered_result) -> go.Figure:
    """生成仅显示设备使用的甘特图"""
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots

    fig = make_subplots(
        rows=1, cols=1,
        subplot_titles=('设备使用甘特图',)
    )

    equipment_colors = {
        '心电监护仪': '#E91E63',
        '呼吸机': '#9C27B0',
        '除颤仪': '#673AB7',
        '输液泵': '#3F51B5',
        '其他': '#607D8B'
    }

    equipment_usages = sorted(
        filtered_result.equipment_usages,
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
                showlegend=True
            ))

    fig.update_layout(
        title={'text': '设备使用甘特图', 'font': {'size': 18}},
        xaxis_title='时间（分钟）',
        yaxis_title='设备',
        height=max(400, len(equipment_ids) * 30 + 150),
        showlegend=True,
        legend=dict(
            title='设备类型',
            yanchor='top',
            y=0.99,
            xanchor='left',
            x=1.02
        )
    )

    return fig


def _fig_to_html_buffer(fig) -> bytes:
    """将Plotly图转换为HTML字节流用于下载"""
    import io
    buffer = io.BytesIO()
    try:
        fig.write_html(buffer, include_plotlyjs='cdn')
        buffer.seek(0)
        return buffer.getvalue()
    except Exception:
        return None


def render_bottleneck_page(result) -> None:
    """
    渲染瓶颈分析页面

    Args:
        result: SimulationResult对象
    """
    st.subheader("🔍 瓶颈分析")

    # 返回按钮
    if st.button("← 返回概览"):
        st.session_state.page = "overview"
        st.rerun()

    bottleneck_analyzer = BottleneckAnalyzer()
    wait_times = bottleneck_analyzer.calculate_wait_times(result)
    bottlenecks = bottleneck_analyzer.rank_bottlenecks(result)
    utilization = bottleneck_analyzer.identify_bottleneck_resources(result, utilization_threshold=0.8)

    # 分环节等待时间柱状图
    st.markdown("**各环节等待时间**")
    import plotly.graph_objects as go

    if bottlenecks:
        stages = [b['stage'] for b in bottlenecks]
        mean_waits = [b['mean_wait_time'] for b in bottlenecks]
        max_waits = [b['max_wait_time'] for b in bottlenecks]

        fig = go.Figure()
        fig.add_trace(go.Bar(
            x=stages,
            y=mean_waits,
            name='平均等待',
            marker_color='#FF5722',
            text=[f'{w:.1f}' for w in mean_waits],
            textposition='outside'
        ))
        fig.add_trace(go.Bar(
            x=stages,
            y=max_waits,
            name='最大等待',
            marker_color='#FF9800',
            text=[f'{w:.1f}' for w in max_waits],
            textposition='outside'
        ))
        fig.update_layout(
            title='各环节等待时间统计',
            xaxis_title='环节',
            yaxis_title='等待时间（分钟）',
            barmode='group',
            height=400
        )
        st.plotly_chart(fig, use_container_width=True)

    # 资源利用率热力图
    st.markdown("**资源利用率热力图（按时间×资源）**")

    # 选择资源类型
    heatmap_resource_type = st.radio(
        "选择资源类型",
        options=["护士", "设备"],
        horizontal=True,
        help="选择要显示的资源利用率热力图"
    )

    # 获取利用率数据
    import plotly.graph_objects as go
    import numpy as np

    time_resolved_util = bottleneck_analyzer.calculate_utilization_over_time(result, time_interval=30.0)

    if heatmap_resource_type == "护士":
        matrix = time_resolved_util['nurse_matrix']
        title = "护士利用率热力图"
        y_title = "护士"
    else:
        matrix = time_resolved_util['equipment_matrix']
        title = "设备利用率热力图"
        y_title = "设备"

    if matrix and time_resolved_util['time_intervals']:
        # 构建热力图数据
        resource_ids = sorted(matrix.keys())
        z_data = []
        hover_text = []

        interval_labels = []
        for i, (start, end) in enumerate(time_resolved_util['time_intervals']):
            interval_labels.append(f"{int(start)}-{int(end)}")

        for resource_id in resource_ids:
            z_row = matrix[resource_id]
            z_data.append([min(z, 1.0) for z in z_row])
            hover_row = []
            for i, z in enumerate(z_row):
                hover_row.append(f"{resource_id}<br>时间:{interval_labels[i]}<br>利用率:{z*100:.1f}%")
            hover_text.append(hover_row)

        # 创建热力图
        fig_heatmap = go.Figure(data=go.Heatmap(
            z=z_data,
            x=interval_labels,
            y=resource_ids,
            colorscale='RdYlGn_r',
            zmin=0,
            zmax=1,
            text=hover_text,
            hoverinfo='text',
            colorbar=dict(
                title="利用率",
                tickvals=[0, 0.25, 0.5, 0.75, 1.0],
                ticktext=['0%', '25%', '50%', '75%', '100%']
            )
        ))
        fig_heatmap.update_layout(
            title=title,
            xaxis_title='时间区间（分钟）',
            yaxis_title=y_title,
            height=max(300, len(resource_ids) * 30 + 100)
        )
        st.plotly_chart(fig_heatmap, use_container_width=True)

        # 添加80%阈值参考线
        st.info("🟥 红色区域表示利用率≥80%，为潜在瓶颈")
    else:
        st.info("暂无足够的热力图数据")

    st.markdown("---")

    # 资源利用率表格
    st.markdown("**资源利用率详情**")

    util_col1, util_col2 = st.columns(2)

    with util_col1:
        st.markdown("👩‍⚕️ 护士利用率")
        nurse_util = bottleneck_analyzer._calculate_nurse_utilization(result)
        if nurse_util:
            nurse_df_data = [
                {"护士ID": nid, "利用率": f"{util * 100:.1f}%", "状态": "⚠️ 瓶颈" if util >= 0.8 else "正常"}
                for nid, util in sorted(nurse_util.items())
            ]
            st.dataframe(nurse_df_data, use_container_width=True, hide_index=True)
        else:
            st.info("暂无护士数据")

    with util_col2:
        st.markdown("🔧 设备利用率")
        equip_util = bottleneck_analyzer._calculate_equipment_utilization(result)
        if equip_util:
            equip_df_data = [
                {"设备ID": eid, "利用率": f"{util * 100:.1f}%", "状态": "⚠️ 瓶颈" if util >= 0.8 else "正常"}
                for eid, util in sorted(equip_util.items())
            ]
            st.dataframe(equip_df_data, use_container_width=True, hide_index=True)
        else:
            st.info("暂无设备数据")

    # 瓶颈排序列表
    st.markdown("**瓶颈环节排序**")
    if bottlenecks and bottlenecks[0]['mean_wait_time'] > 0:
        bottleneck_data = [
            {"环节": b['stage'], "平均等待(min)": f"{b['mean_wait_time']:.1f}", "最大等待": f"{b['max_wait_time']:.1f}", "严重程度": b['severity']}
            for b in bottlenecks
        ]
        st.dataframe(bottleneck_data, use_container_width=True, hide_index=True)
    else:
        st.success("未发现明显瓶颈")

    # 生成并下载瓶颈报告
    st.markdown("---")
    if st.button("📄 生成瓶颈分析报告"):
        report = bottleneck_analyzer.generate_bottleneck_report(result)
        st.markdown(report)

    # 下载报告按钮
    report = bottleneck_analyzer.generate_bottleneck_report(result)
    st.download_button(
        label="📥 下载瓶颈报告 (Markdown)",
        data=report,
        file_name="bottleneck_report.md",
        mime="text/markdown",
        use_container_width=True
    )

    # AI文字摘要
    st.markdown("---")
    st.markdown("**🤖 AI智能总结**")
    st.markdown("基于仿真数据自动生成通俗易懂的瓶颈分析摘要")

    if st.button("📝 生成AI总结", use_container_width=True):
        with st.spinner("正在生成AI总结..."):
            summarizer = LLMSummarizer()
            summary = summarizer.summarize_bottleneck_report(result)
            st.markdown(summary)


def render_comparison_page() -> None:
    """
    渲染多方案比对页面
    支持用户添加自定义方案并进行多方案比对分析
    """
    st.subheader("📁 多方案比对")

    # 返回按钮
    if st.button("← 返回概览"):
        st.session_state.page = "overview"
        st.rerun()

    # 初始化session state中的方案列表
    if 'scenarios' not in st.session_state:
        st.session_state.scenarios = [
            {
                'name': '保守方案',
                'num_beds': 3,
                'num_nurses': 4,
                'num_equipment': {"心电监护仪": 3, "呼吸机": 1, "除颤仪": 1, "输液泵": 4}
            },
            {
                'name': '标准方案',
                'num_beds': 5,
                'num_nurses': 6,
                'num_equipment': {"心电监护仪": 4, "呼吸机": 2, "除颤仪": 2, "输液泵": 6}
            },
            {
                'name': '扩充方案',
                'num_beds': 8,
                'num_nurses': 10,
                'num_equipment': {"心电监护仪": 6, "呼吸机": 3, "除颤仪": 3, "输液泵": 10}
            }
        ]

    # 方案配置区域
    st.markdown("**方案配置**")
    st.markdown("添加、编辑或删除方案进行比对分析")

    # 显示已添加的方案
    scenarios = st.session_state.scenarios

    # 方案卡片编辑
    scenarios_to_remove = []

    for idx, scenario in enumerate(scenarios):
        with st.expander(f"方案 {idx + 1}: {scenario['name']}", expanded=True):
            col1, col2 = st.columns([3, 1])

            with col1:
                # 方案名称
                new_name = st.text_input(
                    "方案名称",
                    value=scenario['name'],
                    key=f"scenario_name_{idx}",
                    help="方案的显示名称"
                )
                scenario['name'] = new_name

                # 基本配置
                config_col1, config_col2, config_col3 = st.columns(3)

                with config_col1:
                    scenario['num_beds'] = st.number_input(
                        "床位数",
                        min_value=1,
                        max_value=20,
                        value=scenario['num_beds'],
                        key=f"scenario_beds_{idx}",
                        help="抢救室床位数量"
                    )

                with config_col2:
                    scenario['num_nurses'] = st.number_input(
                        "护士人数",
                        min_value=1,
                        max_value=30,
                        value=scenario['num_nurses'],
                        key=f"scenario_nurses_{idx}",
                        help="护士数量"
                    )

                with config_col3:
                    scenario['runs'] = st.number_input(
                        "运行次数",
                        min_value=1,
                        max_value=10,
                        value=3,
                        key=f"scenario_runs_{idx}",
                        help="每个方案仿真运行次数"
                    )

                # 设备配置
                st.markdown("**设备配置**")
                equip_col1, equip_col2 = st.columns(2)

                with equip_col1:
                    scenario['num_equipment']['心电监护仪'] = st.number_input(
                        "心电监护仪",
                        min_value=1,
                        max_value=20,
                        value=scenario['num_equipment'].get('心电监护仪', 3),
                        key=f"scenario_monitor_{idx}",
                        help="心电监护仪数量"
                    )
                    scenario['num_equipment']['呼吸机'] = st.number_input(
                        "呼吸机",
                        min_value=1,
                        max_value=10,
                        value=scenario['num_equipment'].get('呼吸机', 1),
                        key=f"scenario_ventilator_{idx}",
                        help="呼吸机数量"
                    )

                with equip_col2:
                    scenario['num_equipment']['除颤仪'] = st.number_input(
                        "除颤仪",
                        min_value=1,
                        max_value=10,
                        value=scenario['num_equipment'].get('除颤仪', 1),
                        key=f"scenario_defibrillator_{idx}",
                        help="除颤仪数量"
                    )
                    scenario['num_equipment']['输液泵'] = st.number_input(
                        "输液泵",
                        min_value=1,
                        max_value=20,
                        value=scenario['num_equipment'].get('输液泵', 4),
                        key=f"scenario_infusion_{idx}",
                        help="输液泵数量"
                    )

            with col2:
                st.markdown("")  # spacing
                st.markdown("")
                if st.button("🗑️ 删除", key=f"scenario_remove_{idx}"):
                    scenarios_to_remove.append(idx)

    # 删除选中的方案
    for idx in sorted(scenaries_to_remove, reverse=True):
        st.session_state.scenarios.pop(idx)
        st.rerun()

    # 添加新方案按钮
    st.markdown("---")
    add_col1, add_col2 = st.columns([1, 3])

    with add_col1:
        if st.button("➕ 添加方案", use_container_width=True):
            new_scenario = {
                'name': f'方案{len(st.session_state.scenarios) + 1}',
                'num_beds': 5,
                'num_nurses': 6,
                'num_equipment': {"心电监护仪": 4, "呼吸机": 2, "除颤仪": 2, "输液泵": 6}
            }
            st.session_state.scenarios.append(new_scenario)
            st.rerun()

    # 快速添加预设方案
    with add_col2:
        preset_options = ["添加预设方案...", "保守方案", "标准方案", "扩充方案"]
        selected_preset = st.selectbox(
            "快速添加预设方案",
            options=preset_options,
            key="preset_selector",
            help="快速添加预定义方案"
        )

        if selected_preset != "添加预设方案...":
            # 检查是否已存在同名方案
            existing_names = [s['name'] for s in st.session_state.scenarios]
            if selected_preset not in existing_names:
                if selected_preset == "保守方案":
                    new_scenario = {
                        'name': '保守方案',
                        'num_beds': 3,
                        'num_nurses': 4,
                        'num_equipment': {"心电监护仪": 3, "呼吸机": 1, "除颤仪": 1, "输液泵": 4}
                    }
                elif selected_preset == "标准方案":
                    new_scenario = {
                        'name': '标准方案',
                        'num_beds': 5,
                        'num_nurses': 6,
                        'num_equipment': {"心电监护仪": 4, "呼吸机": 2, "除颤仪": 2, "输液泵": 6}
                    }
                else:
                    new_scenario = {
                        'name': '扩充方案',
                        'num_beds': 8,
                        'num_nurses': 10,
                        'num_equipment': {"心电监护仪": 6, "呼吸机": 3, "除颤仪": 3, "输液泵": 10}
                    }
                st.session_state.scenarios.append(new_scenario)
                st.rerun()
            else:
                st.warning(f"方案 '{selected_preset}' 已存在")

    st.markdown("---")

    # 运行比对
    st.markdown(f"**当前方案数量: {len(st.session_state.scenarios)}**")

    if len(st.session_state.scenarios) < 2:
        st.warning("请至少添加2个方案进行比对")
    elif len(st.session_state.scenarios) > 6:
        st.warning("方案数量过多可能会导致仿真时间较长，建议不超过6个方案")
    else:
        if st.button("🚀 运行多方案比对", type="primary", use_container_width=True):
            if not st.session_state.scenarios:
                st.warning("请至少添加一个方案")
                return

            scenarios = st.session_state.scenarios

            with st.spinner(f"正在运行 {len(scenarios)} 个方案的仿真，请稍候..."):
                # 使用进度条
                progress_bar = st.progress(0)
                status_text = st.empty()

                comparator = MultiScenarioComparator()
                config = st.session_state.config

                # 为每个方案运行仿真，显示进度
                all_results = []
                total_ops = len(scenarios)

                for i, scenario in enumerate(scenarios):
                    status_text.text(f"正在仿真方案 {i + 1}/{total_ops}: {scenario['name']}")
                    progress_bar.progress((i + 1) / total_ops)

                    runs = scenario.get('runs', 3)
                    result = comparator.run_multiple_scenarios(
                        config,
                        [{'name': scenario['name'], **scenario}],
                        n_runs_per_scenario=runs
                    )
                    all_results.extend(result)

                progress_bar.empty()
                status_text.empty()

                # 生成比对表格
                st.markdown("---")
                st.markdown("**方案比对结果**")
                df = comparator.generate_comparison_table(all_results)
                st.dataframe(df, use_container_width=True)

                # 高亮最优方案
                recommendation = comparator.recommend_best_scenario(all_results)

                # 生成比对图表
                st.markdown("**可视化对比**")
                fig = comparator.generate_comparison_chart(all_results)
                st.plotly_chart(fig, use_container_width=True)

                # 显示最优方案推荐
                if recommendation['recommended']:
                    st.success(
                        f"🏆 **推荐方案: {recommendation['recommended']}** "
                        f"(综合得分: {recommendation['recommended_score']['total_score']:.1f})"
                    )

                    # 显示推荐理由
                    with st.expander("📋 查看推荐理由和详细得分"):
                        score_details = recommendation['recommended_score']
                        st.markdown("**各维度得分:**")
                        st.markdown(f"- 平均等待时间得分: {score_details.get('wait_time_score', 0):.1f}/100")
                        st.markdown(f"- 护士利用率得分: {score_details.get('nurse_util_score', 0):.1f}/100")
                        st.markdown(f"- 设备利用率得分: {score_details.get('equipment_util_score', 0):.1f}/100")
                        st.markdown(f"- 床位利用率得分: {score_details.get('bed_util_score', 0):.1f}/100")
                        st.markdown(f"- 总停留时间得分: {score_details.get('total_stay_score', 0):.1f}/100")
                else:
                    st.info("未能确定最优方案，请查看详细比对结果")

                # 保存比对报告
                st.markdown("---")
                report = comparator.save_comparison_report(all_results, "comparison_report.md")
                st.download_button(
                    label="📥 下载比对报告 (Markdown)",
                    data=report,
                    file_name="comparison_report.md",
                    mime="text/markdown",
                    use_container_width=True
                )

                # 将结果保存到session state用于后续查看
                st.session_state.comparison_results = all_results
                st.session_state.comparison_recommendation = recommendation

                # AI文字摘要
                st.markdown("---")
                st.markdown("**🤖 AI智能总结**")
                st.markdown("基于多方案比对结果自动生成通俗易懂的推荐说明")

                if st.button("📝 生成AI总结", key="ai_summary_comparison", use_container_width=True):
                    with st.spinner("正在生成AI总结..."):
                        summarizer = LLMSummarizer()
                        summary = summarizer.summarize_comparison(all_results)
                        st.markdown(summary)


def render_export_page(result) -> None:
    """
    渲染数据导出页面

    Args:
        result: SimulationResult对象
    """
    st.subheader("📥 数据导出")

    # 返回按钮
    if st.button("← 返回概览"):
        st.session_state.page = "overview"
        st.rerun()

    export_manager = ExportManager()

    # 导出格式选择
    export_format = st.radio(
        "选择导出格式",
        options=["Excel", "CSV", "JSON"],
        horizontal=True,
        help="选择数据导出格式"
    )

    export_col1, export_col2, export_col3 = st.columns(3)

    if export_format == "Excel":
        with export_col1:
            if st.button("📊 导出患者事件", use_container_width=True):
                try:
                    export_manager.export_patient_events_to_excel(result, "patient_events.xlsx")
                    st.success("患者事件已导出到 patient_events.xlsx")
                except Exception as e:
                    st.error(f"导出失败: {str(e)}")

        with export_col2:
            if st.button("👩‍⚕️ 导出护士任务", use_container_width=True):
                try:
                    export_manager.export_nurse_tasks_to_excel(result, "nurse_tasks.xlsx")
                    st.success("护士任务已导出到 nurse_tasks.xlsx")
                except Exception as e:
                    st.error(f"导出失败: {str(e)}")

        with export_col3:
            if st.button("🔧 导出设备使用", use_container_width=True):
                try:
                    export_manager.export_equipment_usage_to_excel(result, "equipment_usage.xlsx")
                    st.success("设备使用已导出到 equipment_usage.xlsx")
                except Exception as e:
                    st.error(f"导出失败: {str(e)}")

    elif export_format == "CSV":
        if st.button("📁 导出所有数据到CSV", type="primary", use_container_width=True):
            try:
                export_manager.export_all_to_csv(result, "csv_export")
                st.success("所有数据已导出到 csv_export/ 目录")
                st.markdown("导出文件:")
                st.markdown("- csv_export/patient_events.csv")
                st.markdown("- csv_export/nurse_tasks.csv")
                st.markdown("- csv_export/equipment_usage.csv")
            except Exception as e:
                st.error(f"导出失败: {str(e)}")

    else:  # JSON
        if st.button("📋 导出汇总统计到JSON", type="primary", use_container_width=True):
            try:
                export_manager.export_summary_to_json(result, "simulation_summary.json")
                st.success("汇总统计已导出到 simulation_summary.json")
            except Exception as e:
                st.error(f"导出失败: {str(e)}")

    # 数据预览
    st.markdown("---")
    st.markdown("**数据预览**")

    preview_tabs = st.tabs(["患者事件", "护士任务", "设备使用"])

    with preview_tabs[0]:
        st.dataframe(
            [{
                '患者ID': e.patient_id,
                '事件类型': e.event_type,
                '开始': f"{e.start_time:.1f}",
                '结束': f"{e.end_time:.1f}",
                '持续': f"{e.duration:.1f}",
                '资源': e.resource_id or '-',
                '优先级': e.priority
            } for e in result.patient_events[:20]],
            use_container_width=True,
            hide_index=True
        )
        if len(result.patient_events) > 20:
            st.info(f"共 {len(result.patient_events)} 条记录，显示前20条")

    with preview_tabs[1]:
        st.dataframe(
            [{
                '护士ID': t.nurse_id,
                '任务类型': t.task_type,
                '患者ID': t.patient_id,
                '开始': f"{t.start_time:.1f}",
                '结束': f"{t.end_time:.1f}",
                '持续': f"{t.duration:.1f}"
            } for t in result.nurse_tasks[:20]],
            use_container_width=True,
            hide_index=True
        )
        if len(result.nurse_tasks) > 20:
            st.info(f"共 {len(result.nurse_tasks)} 条记录，显示前20条")

    with preview_tabs[2]:
        st.dataframe(
            [{
                '设备ID': u.equipment_id,
                '设备类型': u.equipment_type,
                '患者ID': u.patient_id,
                '开始': f"{u.start_time:.1f}",
                '结束': f"{u.end_time:.1f}",
                '持续': f"{u.duration:.1f}"
            } for u in result.equipment_usages[:20]],
            use_container_width=True,
            hide_index=True
        )
        if len(result.equipment_usages) > 20:
            st.info(f"共 {len(result.equipment_usages)} 条记录，显示前20条")


def render_data_import_page() -> None:
    """
    渲染数据导入页面
    支持上传 Excel/CSV 文件，预览数据，配置字段映射
    """
    st.subheader("📂 数据导入")

    # 返回按钮
    if st.button("← 返回概览"):
        st.session_state.page = "overview"
        st.rerun()

    # 初始化 session state
    if 'imported_data' not in st.session_state:
        st.session_state.imported_data = None
    if 'field_mapping' not in st.session_state:
        st.session_state.field_mapping = None

    # 文件上传区域
    st.markdown("**上传数据文件**")
    st.markdown("支持 Excel (.xlsx) 或 CSV (.csv) 格式，包含患者事件、护士任务、设备使用数据")

    uploaded_file = st.file_uploader(
        "选择文件",
        type=['xlsx', 'csv'],
        help="上传包含仿真数据的 Excel 或 CSV 文件"
    )

    if uploaded_file is not None:
        # 读取文件
        try:
            import pandas as pd
            import io

            if uploaded_file.name.endswith('.csv'):
                df = pd.read_csv(uploaded_file)
            else:
                df = pd.read_excel(uploaded_file)

            st.success(f"✅ 文件读取成功！共 {len(df)} 行")

            # 数据预览
            st.markdown("---")
            st.markdown("**数据预览（前20行）**")
            st.dataframe(df.head(20), use_container_width=True, hide_index=True)

            # 字段映射配置
            st.markdown("---")
            st.markdown("**字段映射配置**")
            st.markdown("将上传文件的列映射到系统字段")

            # 获取可用的列名
            available_columns = list(df.columns)

            # 定义系统字段及其映射选项
            field_options = ['-- 不映射 --'] + available_columns

            mapping_col1, mapping_col2 = st.columns(2)

            with mapping_col1:
                patient_id_col = st.selectbox(
                    "患者ID字段",
                    options=field_options,
                    index=0,
                    key="mapping_patient_id",
                    help="映射患者唯一标识字段"
                )

                event_type_col = st.selectbox(
                    "事件类型字段",
                    options=field_options,
                    index=0,
                    key="mapping_event_type",
                    help="映射事件类型（如：到达、分诊、处置、检查、转运、离院）"
                )

                start_time_col = st.selectbox(
                    "开始时间字段",
                    options=field_options,
                    index=0,
                    key="mapping_start_time",
                    help="映射事件开始时间（分钟）"
                )

            with mapping_col2:
                end_time_col = st.selectbox(
                    "结束时间字段",
                    options=field_options,
                    index=0,
                    key="mapping_end_time",
                    help="映射事件结束时间（分钟）"
                )

                resource_id_col = st.selectbox(
                    "资源ID字段（可选）",
                    options=field_options,
                    index=0,
                    key="mapping_resource_id",
                    help="映射占用的资源ID（如护士ID、床位ID、设备ID）"
                )

                priority_col = st.selectbox(
                    "优先级字段（可选）",
                    options=field_options,
                    index=0,
                    key="mapping_priority",
                    help="映射患者优先级（1-4）"
                )

            # 保存映射配置
            field_mapping = {
                'patient_id': patient_id_col if patient_id_col != '-- 不映射 --' else None,
                'event_type': event_type_col if event_type_col != '-- 不映射 --' else None,
                'start_time': start_time_col if start_time_col != '-- 不映射 --' else None,
                'end_time': end_time_col if end_time_col != '-- 不映射 --' else None,
                'resource_id': resource_id_col if resource_id_col != '-- 不映射 --' else None,
                'priority': priority_col if priority_col != '-- 不映射 --' else None,
            }
            st.session_state.field_mapping = field_mapping

            # 数据验证
            st.markdown("---")
            st.markdown("**数据验证**")

            validation_errors = []
            validation_warnings = []

            # 检查必需字段
            if field_mapping['patient_id'] is None:
                validation_errors.append("缺少患者ID字段映射")
            if field_mapping['event_type'] is None:
                validation_errors.append("缺少事件类型字段映射")
            if field_mapping['start_time'] is None:
                validation_errors.append("缺少开始时间字段映射")
            if field_mapping['end_time'] is None:
                validation_errors.append("缺少结束时间字段映射")

            # 检查时间字段类型
            if field_mapping['start_time']:
                try:
                    pd.to_numeric(df[field_mapping['start_time']], errors='raise')
                except:
                    validation_errors.append(f"开始时间字段 '{field_mapping['start_time']}' 包含非数值数据")

            if field_mapping['end_time']:
                try:
                    pd.to_numeric(df[field_mapping['end_time']], errors='raise')
                except:
                    validation_errors.append(f"结束时间字段 '{field_mapping['end_time']}' 包含非数值数据")

            # 检查事件类型值
            if field_mapping['event_type']:
                unique_event_types = df[field_mapping['event_type']].dropna().unique()
                valid_event_types = ['到达', '分诊', '处置', '检查', '转运', '离院', 'arrival', 'triage', 'treatment', 'examination', 'transfer', 'discharge']
                invalid_types = [et for et in unique_event_types if str(et) not in valid_event_types]
                if invalid_types:
                    validation_warnings.append(f"发现未知事件类型: {invalid_types}，系统将尝试自动转换")

            # 显示验证结果
            if validation_errors:
                for error in validation_errors:
                    st.error(f"❌ {error}")
            else:
                st.success("✅ 字段映射验证通过")

            if validation_warnings:
                for warning in validation_warnings:
                    st.warning(f"⚠️ {warning}")

            # 加载数据按钮
            st.markdown("---")
            if st.button("📥 加载数据到仿真系统", type="primary", use_container_width=True, disabled=bool(validation_errors)):
                try:
                    # 转换数据并创建 SimulationResult
                    from .models import PatientEvent, NurseTask, EquipmentUsage, SimulationResult

                    patient_events = []
                    for _, row in df.iterrows():
                        # 转换事件类型
                        event_type = str(row[field_mapping['event_type']])
                        # 标准化事件类型
                        event_type_map = {
                            '到达': '到达', 'arrival': '到达',
                            '分诊': '分诊', 'triage': '分诊',
                            '处置': '处置', 'treatment': '处置',
                            '检查': '检查', 'examination': '检查',
                            '转运': '转运', 'transfer': '转运',
                            '离院': '离院', 'discharge': '离院'
                        }
                        event_type = event_type_map.get(event_type, event_type)

                        patient_events.append(PatientEvent(
                            patient_id=str(row[field_mapping['patient_id']]),
                            event_type=event_type,
                            start_time=float(row[field_mapping['start_time']]),
                            end_time=float(row[field_mapping['end_time']]),
                            resource_id=str(row[field_mapping['resource_id']]) if field_mapping['resource_id'] and pd.notna(row[field_mapping['resource_id']]) else None,
                            priority=int(row[field_mapping['priority']]) if field_mapping['priority'] and pd.notna(row[field_mapping['priority']]) else 3
                        ))

                    # 创建 SimulationResult
                    result = SimulationResult(
                        patient_events=patient_events,
                        nurse_tasks=[],  # 护士任务需从单独的文件导入
                        equipment_usages=[]  # 设备使用需从单独的文件导入
                    )

                    # 保存到 session state
                    st.session_state.simulation_result = result
                    st.session_state.imported_data = True

                    st.success(f"✅ 成功加载 {len(patient_events)} 条患者事件数据！")
                    st.info("注意：护士任务和设备使用数据需要单独导入（暂不支持）")

                    # 跳转到概览页面
                    st.session_state.page = "overview"
                    st.rerun()

                except Exception as e:
                    st.error(f"❌ 数据加载失败: {str(e)}")

        except Exception as e:
            st.error(f"❌ 文件读取失败: {str(e)}")
    else:
        # 显示导入说明
        st.markdown("---")
        st.markdown("**📋 导入说明**")

        st.markdown("""
        ### 支持的文件格式

        **Excel 文件 (.xlsx)**
        - 必须包含以下列：
          - `patient_id`：患者唯一标识
          - `event_type`：事件类型（到达/分诊/处置/检查/转运/离院）
          - `start_time`：事件开始时间（分钟）
          - `end_time`：事件结束时间（分钟）
        - 可选列：
          - `resource_id`：占用的资源ID
          - `priority`：患者优先级（1-4）

        **CSV 文件 (.csv)**
        - 格式要求与 Excel 相同

        ### 数据映射示例

        | patient_id | event_type | start_time | end_time | resource_id | priority |
        |------------|------------|------------|----------|-------------|----------|
        | P0001 | 分诊 | 0.0 | 5.0 | N1 | 2 |
        | P0001 | 处置 | 5.0 | 40.0 | B1 | 2 |
        | P0001 | 检查 | 40.0 | 60.0 | E1 | 2 |
        | P0001 | 转运 | 60.0 | 70.0 | N2 | 2 |
        | P0001 | 离院 | 70.0 | 70.0 | - | 2 |
        """)

        # 模板下载
        st.markdown("---")
        st.markdown("**📥 下载导入模板**")

        template_col1, template_col2 = st.columns(2)

        with template_col1:
            # 生成 Excel 模板
            if st.button("📊 Excel 模板", use_container_width=True):
                try:
                    import pandas as pd
                    from io import BytesIO

                    template_data = {
                        'patient_id': ['P0001', 'P0001', 'P0001', 'P0001', 'P0001'],
                        'event_type': ['分诊', '处置', '检查', '转运', '离院'],
                        'start_time': [0.0, 5.0, 40.0, 60.0, 70.0],
                        'end_time': [5.0, 40.0, 60.0, 70.0, 70.0],
                        'resource_id': ['B1', 'B1', 'E1', '', ''],
                        'priority': [2, 2, 2, 2, 2]
                    }
                    template_df = pd.DataFrame(template_data)

                    buffer = BytesIO()
                    with pd.ExcelWriter(buffer, engine='openpyxl') as writer:
                        template_df.to_excel(writer, sheet_name='患者事件', index=False)

                    buffer.seek(0)
                    st.download_button(
                        label="下载 patient_events_template.xlsx",
                        data=buffer.getvalue(),
                        file_name="patient_events_template.xlsx",
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        use_container_width=True
                    )
                except Exception as e:
                    st.error(f"模板生成失败: {str(e)}")

        with template_col2:
            # 生成 CSV 模板
            if st.button("📄 CSV 模板", use_container_width=True):
                try:
                    import pandas as pd
                    from io import StringIO

                    template_data = {
                        'patient_id': ['P0001', 'P0001', 'P0001', 'P0001', 'P0001'],
                        'event_type': ['分诊', '处置', '检查', '转运', '离院'],
                        'start_time': [0.0, 5.0, 40.0, 60.0, 70.0],
                        'end_time': [5.0, 40.0, 60.0, 70.0, 70.0],
                        'resource_id': ['B1', 'B1', 'E1', '', ''],
                        'priority': [2, 2, 2, 2, 2]
                    }
                    template_df = pd.DataFrame(template_data)

                    csv_buffer = StringIO()
                    template_df.to_csv(csv_buffer, index=False, encoding='utf-8-sig')

                    st.download_button(
                        label="下载 patient_events_template.csv",
                        data=csv_buffer.getvalue(),
                        file_name="patient_events_template.csv",
                        mime="text/csv",
                        use_container_width=True
                    )
                except Exception as e:
                    st.error(f"模板生成失败: {str(e)}")
    """
    渲染欢迎页面

    Args:
        config: SimulationConfig对象
    """
    col1, col2, col3 = st.columns([1, 2, 1])

    with col2:
        st.info("👈 请在左侧配置仿真参数，然后点击「运行仿真」开始")

        st.markdown("""
        ## 🏥 系统简介

        急诊抢救室多维度资源联动仿真系统基于离散事件仿真（DES）技术，
        模拟急诊抢救室的患者流转过程，帮助管理者：

        - 📊 **可视化分析**：多维度甘特图展示患者流转、护士工作量、设备占用
        - 🔍 **瓶颈识别**：自动识别各环节瓶颈资源
        - 📈 **方案比对**：对比不同资源配置方案的效果
        - 💡 **优化建议**：基于分析结果提供资源配置优化建议

        ## 📋 当前默认配置

        | 参数 | 当前值 |
        |------|--------|
        | 抢救室床位 | {} |
        | 护士人数 | {} |
        | 仿真患者数 | {} |
        | 到达间隔 | {} min |
        """.format(
            config.resources.num_beds,
            config.resources.num_nurses,
            config.n_patients,
            config.arrival.arrival_rate
        ))