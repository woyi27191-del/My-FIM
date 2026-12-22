"""
英超情报模型 - 稳定启动版
"""

import streamlit as st
import requests
from datetime import datetime, timezone, timedelta

st.set_page_config(
    page_title="英超情报模型",
    page_icon="⚽",
    layout="wide"
)

st.title("⚽ 英超情报模型")
st.caption("Premier League Intelligence Tool · 稳定启动版")

# 显示加载状态
with st.spinner("正在获取英超比赛数据，请稍候..."):
    
    try:
        # 获取FPL数据
        bootstrap = requests.get(
            "https://fantasy.premierleague.com/api/bootstrap-static/",
            timeout=12
        ).json()
        
        teams = {t["id"]: t["name"] for t in bootstrap["teams"]}
        
        fixtures = requests.get(
            "https://fantasy.premierleague.com/api/fixtures/?future=1",
            timeout=12
        ).json()
        
        now = datetime.now(timezone.utc)
        end = now + timedelta(days=5)
        
        upcoming = []
        for f in fixtures:
            if not f.get("kickoff_time"):
                continue
            ko = datetime.fromisoformat(f["kickoff_time"].replace("Z", "+00:00"))
            if now <= ko <= end:
                upcoming.append({
                    "home": teams.get(f["team_h"], "Unknown"),
                    "away": teams.get(f["team_a"], "Unknown"),
                    "kickoff": ko.strftime("%m-%d %H:%M UTC"),
                    "home_id": f["team_h"],
                    "away_id": f["team_a"],
                    "event": f["event"]
                })
        
        upcoming.sort(key=lambda x: x["kickoff"])
        
        if not upcoming:
            st.warning("未来5天暂无英超比赛")
            st.stop()
        
        # 侧边栏选择比赛
        st.sidebar.header("比赛列表")
        options = [f"{m['home']} vs {m['away']}  ({m['kickoff']})" for m in upcoming]
        choice = st.sidebar.radio("选择比赛", options)
        
        selected = upcoming[options.index(choice)]
        
        # 主界面
        st.subheader(f"{selected['home']} vs {selected['away']}")
        st.write(f"**开球时间**：{selected['kickoff']}")
        st.write(f"**轮次**：Gameweek {selected['event']}")
        
        st.markdown("---")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown(f"### 🏠 {selected['home']}")
            st.info("球队风格、伤病、新闻等情报将在下一版完善。当前版本优先保证稳定可用。")
        
        with col2:
            st.markdown(f"### ✈️ {selected['away']}")
            st.info("球队风格、伤病、新闻等情报将在下一版完善。当前版本优先保证稳定可用。")
        
        st.markdown("---")
        st.success("应用已成功启动！数据来自 Fantasy Premier League 官方API。")
        st.caption("说明：这是稳定启动版。确认能正常打开后，我们再逐步把伤病、风格、新闻等情报加回来。")
        
    except Exception as e:
        st.error(f"获取数据时出现问题：{e}")
        st.info("请稍后点击右上角菜单 → Rerun 重试，或联系我继续排查。")