"""
英超情报模型 - Premier League Intelligence Tool
Streamlit 可部署版本 (第一版)
覆盖：伤病、天气、球队新闻、球队风格、伤缺影响分析
"""

import streamlit as st
import requests
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional
import json

# ==================== 页面配置 ====================
st.set_page_config(
    page_title="英超情报模型 | Premier League Intel",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ==================== 数据获取函数 ====================

@st.cache_data(ttl=300)  # 缓存5分钟
def get_fpl_bootstrap():
    """获取 FPL 静态数据（球队、球员等）"""
    try:
        r = requests.get("https://fantasy.premierleague.com/api/bootstrap-static/", timeout=10)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        st.error(f"获取 FPL 基础数据失败: {e}")
        return None


@st.cache_data(ttl=180)
def get_upcoming_fixtures(days: int = 5) -> List[Dict]:
    """获取未来 N 天的英超比赛"""
    boot = get_fpl_bootstrap()
    if not boot:
        return []
    
    teams = {t["id"]: t["name"] for t in boot["teams"]}
    short_names = {t["id"]: t["short_name"] for t in boot["teams"]}
    
    try:
        fixtures = requests.get(
            "https://fantasy.premierleague.com/api/fixtures/?future=1",
            timeout=10
        ).json()
    except Exception as e:
        st.error(f"获取赛程失败: {e}")
        return []
    
    now = datetime.now(timezone.utc)
    end = now + timedelta(days=days)
    
    upcoming = []
    for f in fixtures:
        if not f.get("kickoff_time"):
            continue
        ko = datetime.fromisoformat(f["kickoff_time"].replace("Z", "+00:00"))
        if now <= ko <= end:
            upcoming.append({
                "id": f["id"],
                "kickoff": f["kickoff_time"],
                "kickoff_dt": ko,
                "home_id": f["team_h"],
                "away_id": f["team_a"],
                "home": teams.get(f["team_h"], "Unknown"),
                "away": teams.get(f["team_a"], "Unknown"),
                "home_short": short_names.get(f["team_h"], ""),
                "away_short": short_names.get(f["team_a"], ""),
                "event": f["event"],
                "home_diff": f.get("team_h_difficulty"),
                "away_diff": f.get("team_a_difficulty"),
            })
    
    upcoming.sort(key=lambda x: x["kickoff_dt"])
    return upcoming


def get_team_players(team_id: int) -> List[Dict]:
    """获取某队球员列表（用于后续伤病关联）"""
    boot = get_fpl_bootstrap()
    if not boot:
        return []
    players = [
        {
            "id": p["id"],
            "name": p["web_name"],
            "full_name": f"{p['first_name']} {p['second_name']}",
            "position": p["element_type"],  # 1 GK, 2 DEF, 3 MID, 4 FWD
            "status": p["status"],  # a=available, i=injured, d=doubtful, s=suspended, u=unavailable
            "news": p.get("news", ""),
            "chance_of_playing": p.get("chance_of_playing_next_round"),
            "team": p["team"],
        }
        for p in boot["elements"] if p["team"] == team_id
    ]
    return players


def get_injured_or_doubtful(team_id: int) -> List[Dict]:
    """从 FPL 数据中提取伤病/存疑球员（FPL 有一定可信度）"""
    players = get_team_players(team_id)
    injured = []
    for p in players:
        if p["status"] in ("i", "d", "s", "u") or (p["chance_of_playing"] is not None and p["chance_of_playing"] < 75):
            injured.append(p)
    return injured


# ==================== 情报生成（第一版：结构化 + 可扩展） ====================

def generate_style_summary(team_name: str) -> str:
    """球队风格简述（基于公开认知的结构化描述，后续可接真实数据）"""
    styles = {
        "Arsenal": "高位逼抢 + 控制型传控，边路威胁大，注重前场压迫与快速转换。",
        "Aston Villa": "攻守相对平衡，强调中场控制和边路进攻，主场战斗力较强。",
        "Bournemouth": "积极进攻，前场压迫较强，防线有时显得激进。",
        "Brentford": "定位球威胁大，直接打法与高空球利用出色，防守组织严密。",
        "Brighton": "技术流传控，边后卫前插积极，控球率高，风格华丽。",
        "Chelsea": "阵容深度大，战术多变，近期强调快速反击与边路突破。",
        "Crystal Palace": "防守反击为主，边路速度是主要武器，主场顽强。",
        "Everton": "防守优先，身体对抗强，定位球是重要得分手段。",
        "Fulham": "技术流，注重地面传递，中场控制力较好。",
        "Liverpool": "高位逼抢、快速转换、边后卫前插是核心特征，强度极高。",
        "Man City": "极致传控与位置足球，控球率极高，压迫体系成熟。",
        "Man Utd": "反击与边路进攻为主，比赛节奏起伏较大。",
        "Newcastle": "高强度对抗，边路进攻犀利，主场气势足。",
        "Spurs": "进攻型打法，边路速度与前场创造力突出，防线偶有漏洞。",
        "Nott'm Forest": "防守反击，定位球与身体对抗是主要武器。",
        "Leeds": "高强度压迫与快速进攻，比赛开放度高。",
        "Ipswich Town": "积极压迫，整体跑动积极，适应英超强度中。",
        "Hull City": "务实防守反击，注重定位球与身体对抗。",
        "Sunderland": "积极跑动，年轻化阵容，主场气势是优势。",
        "Coventry City": "整体组织较好，反击效率与定位球是主要得分点。",
    }
    return styles.get(team_name, "风格数据待补充，建议结合近期比赛观察。")


def generate_injury_impact(players: List[Dict], team_name: str) -> str:
    """伤缺球员重要性分析"""
    if not players:
        return "目前 FPL 数据显示该队核心球员伤病压力较轻，或暂无明确长期伤缺。"
    
    lines = []
    pos_map = {1: "门将", 2: "后卫", 3: "中场", 4: "前锋"}
    for p in players:
        pos = pos_map.get(p["position"], "球员")
        status_cn = {
            "i": "受伤",
            "d": "存疑",
            "s": "停赛",
            "u": "不可用"
        }.get(p["status"], p["status"])
        chance = p.get("chance_of_playing")
        chance_str = f"{chance}%" if chance is not None else "未知"
        news = p["news"] if p["news"] else "暂无详细说明"
        lines.append(f"- **{p['name']}**（{pos}，{status_cn}，出场概率约{chance_str}）：{news}")
    
    impact = "\n".join(lines)
    impact += f"\n\n**综合影响提示**：以上信息来自 Fantasy Premier League 官方数据。实际赛前伤病可能仍有变化，建议结合赛前发布会与国内平台（懂球帝等）最终确认。"
    return impact


def generate_news_placeholder(team_name: str) -> str:
    """球队周边新闻占位（第一版提示，后续可接搜索）"""
    return f"""目前为第一版原型。真实部署时可接入：
- 网页搜索「{team_name} 最新伤病 / 新闻」
- 懂球帝、直播吧等公开页面摘要
- 官方俱乐部消息

建议手动关注赛前24小时的官方发布会与可靠平台更新。"""


def generate_weather_placeholder(home_team: str) -> str:
    """天气占位（后续可接 OpenWeatherMap）"""
    return f"""天气数据需要接入 OpenWeatherMap 等免费 API（需自行申请 key）。
主场球队：{home_team}
部署时可在 secrets 中配置 API Key 后自动获取比赛日天气预报。"""


def generate_full_report(match: Dict) -> Dict:
    """生成完整情报报告"""
    home = match["home"]
    away = match["away"]
    
    home_injured = get_injured_or_doubtful(match["home_id"])
    away_injured = get_injured_or_doubtful(match["away_id"])
    
    report = {
        "match": f"{home} vs {away}",
        "kickoff": match["kickoff"],
        "home": {
            "name": home,
            "style": generate_style_summary(home),
            "injuries": home_injured,
            "injury_impact": generate_injury_impact(home_injured, home),
            "news": generate_news_placeholder(home),
        },
        "away": {
            "name": away,
            "style": generate_style_summary(away),
            "injuries": away_injured,
            "injury_impact": generate_injury_impact(away_injured, away),
            "news": generate_news_placeholder(away),
        },
        "neutral": {
            "weather": generate_weather_placeholder(home),
            "note": "中立信息包括天气、场地、裁判、历史对阵趋势等。第一版已预留接口。"
        }
    }
    return report


# ==================== 界面 ====================

def main():
    st.title("⚽ 英超情报模型")
    st.caption("Premier League Intelligence Tool · 第一版原型 · 数据来源：Fantasy Premier League API")
    
    st.markdown("---")
    
    # 侧边栏
    with st.sidebar:
        st.header("设置")
        days = st.slider("查看未来天数", 3, 7, 5)
        st.info("当前使用 FPL 免费公开数据。伤病信息来自 FPL 球员状态，具有一定参考价值，但赛前仍需最终核实。")
        if st.button("🔄 刷新数据"):
            st.cache_data.clear()
            st.rerun()
    
    # 获取比赛
    fixtures = get_upcoming_fixtures(days)
    
    if not fixtures:
        st.warning(f"未来 {days} 天暂无英超比赛，或数据获取失败。可尝试增加天数。")
        st.stop()
    
    # 左侧比赛列表 + 右侧详情
    col1, col2 = st.columns([1, 2.2])
    
    with col1:
        st.subheader("比赛列表")
        match_options = {
            f"{m['home']} vs {m['away']}  ({m['kickoff_dt'].strftime('%m-%d %H:%M')} UTC)": m
            for m in fixtures
        }
        selected_label = st.radio(
            "选择比赛",
            list(match_options.keys()),
            label_visibility="collapsed"
        )
        selected_match = match_options[selected_label]
    
    with col2:
        st.subheader(f"{selected_match['home']} vs {selected_match['away']}")
        st.write(f"**开球时间**：{selected_match['kickoff']} (UTC)")
        st.write(f"**轮次**：Gameweek {selected_match['event']}")
        
        report = generate_full_report(selected_match)
        
        # 主队情报
        with st.expander(f"🏠 主队情报 · {report['home']['name']}", expanded=True):
            st.markdown("**球队风格**")
            st.write(report["home"]["style"])
            
            st.markdown("**伤病 / 存疑名单**")
            if report["home"]["injuries"]:
                for p in report["home"]["injuries"]:
                    status_map = {"i": "受伤", "d": "存疑", "s": "停赛", "u": "不可用"}
                    st.write(f"- {p['name']}（{status_map.get(p['status'], p['status'])}） {p['news']}")
            else:
                st.write("目前无明确核心伤缺（基于 FPL 数据）。")
            
            st.markdown("**伤缺影响分析**")
            st.markdown(report["home"]["injury_impact"])
            
            st.markdown("**周边新闻**")
            st.info(report["home"]["news"])
        
        # 客队情报
        with st.expander(f"✈️ 客队情报 · {report['away']['name']}", expanded=True):
            st.markdown("**球队风格**")
            st.write(report["away"]["style"])
            
            st.markdown("**伤病 / 存疑名单**")
            if report["away"]["injuries"]:
                for p in report["away"]["injuries"]:
                    status_map = {"i": "受伤", "d": "存疑", "s": "停赛", "u": "不可用"}
                    st.write(f"- {p['name']}（{status_map.get(p['status'], p['status'])}） {p['news']}")
            else:
                st.write("目前无明确核心伤缺（基于 FPL 数据）。")
            
            st.markdown("**伤缺影响分析**")
            st.markdown(report["away"]["injury_impact"])
            
            st.markdown("**周边新闻**")
            st.info(report["away"]["news"])
        
        # 中立信息
        with st.expander("⚖️ 中立信息", expanded=False):
            st.markdown("**天气**")
            st.write(report["neutral"]["weather"])
            st.markdown("**其他**")
            st.write(report["neutral"]["note"])
    
    st.markdown("---")
    st.caption("""
    **说明（第一版）**  
    - 赛程与球员状态：Fantasy Premier League 官方公开 API（免费、相对稳定）  
    - 伤病数据具有参考价值，但赛前最终名单请以俱乐部官方和可靠平台为准  
    - 球队风格为结构化基础描述，后续可升级为真实战术数据或新闻摘要  
    - 天气与深度新闻预留接口，部署后可继续扩展  
    - 本工具目标是提升情报整理效率，而非替代人工最终判断  
    """)


if __name__ == "__main__":
    main()