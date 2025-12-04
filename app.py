import streamlit as st
import pandas as pd
import io
from logic import CalculatorEngine, GRADES, STANDARDS

# ================= 页面配置 =================
st.set_page_config(
    page_title="学生体质健康计算器",
    page_icon="🏃‍♂️",
    layout="wide"
)

st.title("🏃‍♂️ 学生体质健康标准计算器")
st.markdown("Designed by Jeo | **网页便携版**")

# ================= 侧边栏：全局设置 =================
with st.sidebar:
    st.header("⚙️ 基础设置")
    grade = st.selectbox("选择年级", GRADES, index=9) # 默认高一
    gender = st.radio("选择性别", ["男", "女"])
    
    st.info("💡 **小贴士**\n\n耐力跑时间请使用小数格式输入。\n例如：3分35秒 👉 填 `3.35`")

# 初始化引擎
engine = CalculatorEngine()

# ================= 主体内容：选项卡 =================
tab1, tab2, tab3 = st.tabs(["📝 单人完整计算", "🔍 单项查询", "📂 Excel批量处理"])

# --- Tab 1: 单人完整计算 ---
with tab1:
    st.subheader(f"录入成绩 ({grade} {gender})")
    
    # 获取项目列表
    projects = engine.get_project_list(grade, gender)
    
    # 布局：分为两列
    col1, col2 = st.columns(2)
    inputs = {}
    
    with col1:
        inputs["身高"] = st.number_input("身高 (cm)", min_value=0.0, step=0.1, format="%.1f")
    with col2:
        inputs["体重"] = st.number_input("体重 (kg)", min_value=0.0, step=0.1, format="%.1f")
        
    # 动态生成其他项目输入框
    p_names = list(projects.keys())
    for i, proj in enumerate(p_names):
        if proj == "BMI": continue
        
        # 决定放在左列还是右列
        col = col1 if (i % 2 == 0) else col2
        
        label = proj
        help_txt = "输入数值"
        if "耐力跑" in proj or "1000米" in proj or "800米" in proj:
            label += " (分.秒)"
            help_txt = "例: 3.35 代表 3分35秒"
        elif "50米" in proj and "往返" not in proj:
            label += " (秒)"
        
        with col:
            # 使用 text_input 以支持灵活输入 (反正后面有清洗逻辑)
            inputs[proj] = st.text_input(label, help=help_txt)

    if st.button("🚀 计算总分", type="primary"):
        if inputs["身高"] <= 0 or inputs["体重"] <= 0:
            st.error("请填写有效的身高和体重！")
        else:
            # --- 开始计算 ---
            total_score = 0
            res_data = []
            
            # 1. BMI
            bmi, bmi_lvl, bmi_s = engine.calc_bmi_score(inputs["体重"], inputs["身高"], gender, grade)
            bmi_w = projects.get("BMI", 15)
            total_score += bmi_s * (bmi_w / 100)
            res_data.append(["BMI", f"{bmi} ({bmi_lvl})", bmi_s, bmi_lvl, "-", f"{bmi_w}%"])
            
            # 2. 其他项目
            for proj, weight in projects.items():
                if proj == "BMI": continue
                val_str = inputs.get(proj, "").strip()
                
                if not val_str:
                    res_data.append([proj, "--", 0, "缺考", "-", f"{weight}%"])
                    continue
                    
                final, base, bonus, level, clean = engine.calc_single_score_detail(proj, gender, grade, val_str)
                bonus_str = f"+{bonus}" if bonus > 0 else "-"
                
                # 显示值优化
                display_val = str(clean)
                if "米跑" in proj and "." in str(val_str): display_val = val_str # 保留原始输入格式更直观
                
                res_data.append([proj, display_val, final, level, bonus_str, f"{weight}%"])
                total_score += final * (weight / 100)
            
            final_score = round(total_score, 1)
            final_level = engine.get_level_name(final_score)
            
            # --- 展示结果 ---
            st.divider()
            st.metric("最终总分", f"{final_score} 分", f"等级: {final_level}")
            
            # 详细表格
            df_res = pd.DataFrame(res_data, columns=["项目", "成绩", "得分", "等级", "加分", "权重"])
            st.table(df_res)

# --- Tab 2: 单项查询 ---
with tab2:
    st.subheader("单项分数速查")
    
    col_q1, col_q2 = st.columns(2)
    with col_q1:
        q_proj = st.selectbox("选择项目", ["BMI"] + list(STANDARDS.keys()))
    
    with col_q2:
        if q_proj == "BMI":
            q_h = st.number_input("查询-身高 (cm)", value=170.0)
            q_w = st.number_input("查询-体重 (kg)", value=60.0)
            if st.button("查询BMI"):
                b, l, s = engine.calc_bmi_score(q_w, q_h, gender, grade)
                st.success(f"BMI: {b} | 等级: {l} | 得分: {s}")
        else:
            q_val = st.text_input("输入成绩", help="耐力跑填3.35")
            if st.button("查询分数"):
                if q_val:
                    f, b, bon, l, _ = engine.calc_single_score_detail(q_proj, gender, grade, q_val)
                    bonus_msg = f" (含加分 {bon})" if bon > 0 else ""
                    st.success(f"得分: {f}{bonus_msg} | 等级: {l}")
                else:
                    st.warning("请输入成绩")

# --- Tab 3: Excel 批量处理 ---
with tab3:
    st.subheader("Excel 批量计算与导出")
    
    st.info("上传的Excel必须包含表头：`年级` 和 `性别`。耐力跑请填小数 (3.35)。")
    
    uploaded_file = st.file_uploader("拖入或选择 Excel 文件", type=['xlsx', 'xls'])
    
    if uploaded_file:
        try:
            # 读取所有Sheet
            xls = pd.read_excel(uploaded_file, sheet_name=None)
            
            # 处理逻辑
            output = io.BytesIO()
            with pd.ExcelWriter(output, engine='xlsxwriter') as writer:
                all_logs = []
                
                for sheet_name, df in xls.items():
                    if "年级" not in df.columns or "性别" not in df.columns:
                        all_logs.append(f"⚠️ Sheet [{sheet_name}] 缺少年级/性别列，已跳过")
                        continue
                        
                    results = []
                    for idx, row in df.iterrows():
                        g_cell = str(row["年级"]).strip()
                        s_cell = str(row["性别"]).strip()
                        projs = engine.get_project_list(g_cell, s_cell)
                        
                        stu_res = row.to_dict()
                        tot = 0
                        
                        # BMI
                        h, _ = engine.clean_data(row.get("身高"), "身高")
                        w, _ = engine.clean_data(row.get("体重"), "体重")
                        b, bl, bs = engine.calc_bmi_score(w, h, s_cell, g_cell)
                        stu_res["BMI值"] = b
                        stu_res["BMI得分"] = bs
                        tot += bs * (projs.get("BMI", 15)/100)
                        
                        # Others
                        bonus_txt = []
                        for p, wt in projs.items():
                            if p == "BMI": continue
                            raw = row.get(p)
                            if pd.isna(raw) or raw=="":
                                stu_res[p+"得分"] = 0
                                continue
                            
                            fi, ba, bo, le, cl = engine.calc_single_score_detail(p, s_cell, g_cell, raw)
                            stu_res[p+"得分"] = fi
                            stu_res[p+"等级"] = le
                            if bo > 0: 
                                stu_res[p+"加分"] = bo
                                bonus_txt.append(f"{p}+{bo}")
                            tot += fi * (wt/100)
                        
                        stu_res["加分详情"] = ",".join(bonus_txt)
                        stu_res["总分"] = round(tot, 1)
                        stu_res["等级"] = engine.get_level_name(tot)
                        results.append(stu_res)
                    
                    # 写入Sheet
                    if results:
                        pd.DataFrame(results).to_excel(writer, sheet_name=sheet_name, index=False)
                        all_logs.append(f"✅ Sheet [{sheet_name}] 处理完成，共 {len(results)} 人")
            
                st.success("全部处理完成！")
                for log in all_logs:
                    st.text(log)
                
                # 下载按钮
                st.download_button(
                    label="📥 下载计算结果 (Excel)",
                    data=output.getvalue(),
                    file_name="成绩计算结果.xlsx",
                    mime="application/vnd.ms-excel"
                )
                
        except Exception as e:
            st.error(f"处理出错: {str(e)}")