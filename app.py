import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go

# --- 页面配置 ---
st.set_page_config(page_title="AI 财务分析仪表盘", layout="wide")


# --- 辅助函数：安全获取财报行数据 (解决 KeyError) ---
def get_row(df, possible_names):
    for name in possible_names:
        if name in df.index:
            return df.loc[name]
    return pd.Series(dtype=float)



# --- 界面标题 ---
st.title("📊 全球股票财务分析可视化系统")
st.markdown("该系统自动计算：毛利率、净利率、ROE、流动比率、净现金流及 EPS")

# --- 侧边栏设置 ---
st.sidebar.header("配置选项")
ticker_input = st.sidebar.text_input("输入股票代码 (如 NVDA, AAPL, 700.HK)", value="NVDA").upper()
period_type = st.sidebar.selectbox("数据频率", ["季度 (Quarterly)", "年度 (Annual)"])

try:
    # 加载数据
    with st.spinner('正在从 Yahoo Finance 获取最新财报...'):
        stock = yf.Ticker(ticker_input)

        # 根据选择获取不同周期的报表
        if "Annual" in period_type:
            income_stmt = stock.financials
            balance_sheet = stock.balance_sheet
            cash_flow = stock.cashflow
        else:
            income_stmt = stock.quarterly_financials
            balance_sheet = stock.quarterly_balance_sheet
            cash_flow = stock.quarterly_cashflow

    if income_stmt.empty:
        st.error("未找到财报数据，请确认代码正确或网络环境（建议使用代理）。")
    else:
        # --- 核心指标计算逻辑 ---
        # 1. 提取关键行 (模糊匹配防止报错)
        rev = get_row(income_stmt, ['Total Revenue', 'Operating Revenue'])
        gp = get_row(income_stmt, ['Gross Profit'])
        ni = get_row(income_stmt, ['Net Income', 'Net Income Common Stockholders'])
        equity = get_row(balance_sheet, ['Stockholders Equity', 'Total Equity Gross Minority Interest'])
        ca = get_row(balance_sheet, ['Total Current Assets', 'Current Assets'])
        cl = get_row(balance_sheet, ['Total Current Liabilities', 'Current Liabilities'])
        cf_change = get_row(cash_flow, ['Changes In Cash', 'Net Income'])  # 简化的净现金流

        # 2. 计算比例指标
        gross_margin = (gp / rev * 100).fillna(0)
        net_margin = (ni / rev * 100).fillna(0)
        roe = (ni / equity * 100).fillna(0)
        current_ratio = (ca / cl).fillna(0)

        # 3. 顶部关键指标卡片 (展示最近一期数据)
        latest_idx = income_stmt.columns[0]
        st.subheader(f"📍 {ticker_input} 最新指标摘要 ({latest_idx.date()})")

        m1, m2, m3, m4, m5, m6 = st.columns(6)
        m1.metric("毛利率", f"{gross_margin[0]:.2f}%")
        m2.metric("净利率", f"{net_margin[0]:.2f}%")
        m3.metric("ROE", f"{roe[0]:.2f}%")
        m4.metric("流动比率", f"{current_ratio[0]:.2f}")
        m5.metric("EPS (TTM)", f"{stock.info.get('trailingEps', 'N/A')}")
        m6.metric("净现金流", f"${cf_change[0] / 1e9:.2f}B")

        # --- 数据标签页 ---
        tab1, tab2, tab3, tab4, tab5 = st.tabs(["📊 财务报表", "📈 指标走势", "📅 月度股价", "🔍 原始数据", "ℹ️ 帮助"])

        with tab1:
            col_a, col_b = st.columns(2)
            st.subheader("三大报表详情")
            sub_tab1, sub_tab2, sub_tab3 = st.tabs(
                ["利润表 (Income Statement)", "资产负债表 (Balance Sheet)", "现金流量表 (Cash Flow)"])
            with sub_tab1: st.dataframe(income_stmt)
            with sub_tab2: st.dataframe(balance_sheet)
            with sub_tab3: st.dataframe(cash_flow)

        with tab2:
            st.subheader("核心指标趋势可视化")
            # 创建 Plotly 图表
            fig = go.Figure()
            # 柱状图：收入
            fig.add_trace(go.Bar(x=rev.index, y=rev.values, name="总收入 (Revenue)", marker_color='#1f77b4'))
            # 折线图：净利润
            fig.add_trace(
                go.Scatter(x=ni.index, y=ni.values, name="净利润 (Net Income)", line=dict(color='orange', width=3)))

            fig.update_layout(title="收入与利润走势", barmode='group', hovermode="x unified")
            st.plotly_chart(fig, use_container_width=True)

            # 利润率走势
            fig2 = go.Figure()
            fig2.add_trace(go.Scatter(x=gross_margin.index, y=gross_margin.values, name="毛利率 %"))
            fig2.add_trace(go.Scatter(x=net_margin.index, y=net_margin.values, name="净利率 %"))
            fig2.update_layout(title="利润率变动趋势 (%)")
            st.plotly_chart(fig2, use_container_width=True)

        with tab3:
            st.subheader("月度股价数据 (最近2年)")
            monthly_data = stock.history(period="2y", interval="1mo")

            # 股价折线图
            fig_price = go.Figure()
            fig_price.add_trace(
                go.Scatter(x=monthly_data.index, y=monthly_data['Close'], mode='lines+markers', name="收盘价"))
            fig_price.update_layout(title=f"{ticker_input} 月度收盘价走势", xaxis_title="日期",
                                    yaxis_title="价格 (USD)")
            st.plotly_chart(fig_price, use_container_width=True)

            # 数据表格
            st.dataframe(monthly_data[['Open', 'High', 'Low', 'Close', 'Volume']].sort_index(ascending=False))

        with tab4:
            st.subheader("原始 JSON 信息")
            st.json(stock.info)

        with tab5:
            st.markdown("""
            ### 指标说明：
            - **Gross Margin (毛利率)**: (营业收入 - 营业成本) / 营业收入。反映产品竞争力。
            - **Net Profit Margin (净利率)**: 净利润 / 营业收入。反映公司最终盈利能力。
            - **ROE (净资产收益率)**: 净利润 / 股东权益。衡量资本运作效率。
            - **Current Ratio (流动比率)**: 流动资产 / 流动负债。衡量短期偿债能力（通常 >1 为佳）。
            - **Net Cash Flow (净现金流)**: 本期现金净变动额。
            """)

except Exception as e:
    st.error(f"发生错误: {e}")
    st.info("提示：如果遇到 KeyError，通常是 Yahoo Finance 更改了报表项名称。本程序已尝试自动修复。")

st.sidebar.markdown("---")
st.sidebar.caption("💡 提示：美股代码直接输入即可，港股需加 .HK（如 0700.HK）。")