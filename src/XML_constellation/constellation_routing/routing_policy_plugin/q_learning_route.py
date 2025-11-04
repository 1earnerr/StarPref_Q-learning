import numpy as np
import pickle
import h5py
from math import radians, cos, sin, asin, sqrt
from pathlib import Path

# --------------------------
# Q表持久化配置（路径兼容项目结构）
# --------------------------
Q_TABLE_PATH = Path("data/q_learning/q_table.pkl")
Q_TABLE_PATH.parent.mkdir(parents=True, exist_ok=True)  # 自动创建目录（无则创建）


def load_q_table():
    """加载Q表（首次运行自动初始化空Q表）"""
    if Q_TABLE_PATH.exists():
        with open(Q_TABLE_PATH, "rb") as f:
            q = pickle.load(f)
        print(f"[Q-learning] 已加载Q表（状态数：{len(q)}）：{Q_TABLE_PATH}")
        return q
    else:
        print(f"[Q-learning] 未找到Q表，初始化空Q表")
        return {}


def save_q_table(q_table):
    """保存Q表（避免全局变量冲突，通过参数传入）"""
    with open(Q_TABLE_PATH, "wb") as f:
        pickle.dump(q_table, f)
    print(f"[Q-learning] Q表已保存：{Q_TABLE_PATH}")


# 初始化Q表和计数器（全局变量，训练过程中持续更新）
Q = load_q_table()
step_counter = 0  # 用于定期保存Q表


# --------------------------
# 复用项目的距离计算逻辑（与最短路径算法一致）
# --------------------------
def distance_between_satellite_and_user(groundstation, satellite, t):
    """计算地面站与卫星的球面距离（单位：千米）"""
    longitude1 = groundstation.longitude
    latitude1 = groundstation.latitude
    longitude2 = satellite.longitude[t - 1]  # 适配项目时隙索引（t从1开始，列表从0开始）
    latitude2 = satellite.latitude[t - 1]

    # 哈弗辛公式（考虑地球曲率）
    longitude1, latitude1, longitude2, latitude2 = map(radians, [
        float(longitude1), float(latitude1), float(longitude2), float(latitude2)
    ])
    dlon = longitude2 - longitude1
    dlat = latitude2 - latitude1
    a = sin(dlat / 2) ** 2 + cos(latitude1) * cos(latitude2) * sin(dlon / 2) ** 2
    distance = 2 * asin(sqrt(a)) * 6371.0  # 地球半径6371千米
    return np.round(distance, 3)


# --------------------------
# 核心路由函数（严格遵守插件接口规范）
# --------------------------
def q_learning_route(constellation_name, source, target, sh, t=1):
    """
    Q-learning路由插件（函数名=文件名，参数完全匹配管理器接口）
    参数：
        constellation_name: 星座名称（如"Starlink"）
        source: 源地面站对象（USER.user类实例）
        target: 目标地面站对象（USER.user类实例）
        sh: 壳层对象（constellation.shells[0]）
        t: 时隙（默认值1，与管理器接口一致）
    返回：
        target_routing_path: 路由路径（卫星节点列表，如["satellite_3", "satellite_7"]）
    """
    global Q, step_counter
    # 1. 找到源/目标地面站最近的卫星（路由起点/终点）
    start_sat = get_nearest_satellite(source, sh, t)
    end_sat = get_nearest_satellite(target, sh, t)
    current_sat_id = start_sat.id
    path = [f"satellite_{current_sat_id}"]  # 节点命名与最短路径一致（带前缀）

    # 2. 迭代寻路（限制最大步数避免死循环）
    max_steps = 50
    step = 0
    while current_sat_id != end_sat.id and step < max_steps:
        # 2.1 获取当前状态（基于延迟矩阵、负载）
        state = get_state(current_sat_id, end_sat.id, constellation_name, sh, t)
        # 初始化未见过的状态（避免KeyError）
        if state not in Q:
            valid_actions = get_valid_actions(state)
            Q[state] = {action: 0.0 for action in valid_actions}

        # 2.2 选择动作（ε-贪婪策略）
        action = choose_action(state)
        if not action:
            break  # 无有效动作时终止

        # 2.3 执行动作，计算奖励和下一状态
        next_sat_id = int(action.split("_")[1])  # 从"satellite_x"提取ID
        total_timeslots=2
        next_t = (t % total_timeslots) + 1  # 时隙循环（1-6）
        next_state = get_state(next_sat_id, end_sat.id, constellation_name, sh, next_t)
        reward = calculate_reward(action, state, next_state, t, sh)

        # 2.4 更新Q表
        update_q_table(state, action, reward, next_state)

        # 2.5 每100步保存一次Q表（避免训练中断丢失数据）
        step_counter += 1
        if step_counter % 100 == 0:
            save_q_table(Q)

        # 2.6 移动到下一跳卫星
        current_sat_id = next_sat_id
        path.append(action)
        t = next_t
        step += 1

    return path


# --------------------------
# 辅助函数（状态、动作、奖励定义）
# --------------------------
def get_nearest_satellite(groundstation, sh, t):
    """找到距离地面站最近的卫星（复用最短路径算法逻辑）"""
    min_distance = float("inf")
    nearest_sat = None
    # 遍历壳层中的所有卫星（适配项目壳层-轨道-卫星结构）
    for orbit in sh.orbits:
        for satellite in orbit.satellites:
            dis = distance_between_satellite_and_user(groundstation, satellite, t)
            if dis < min_distance:
                min_distance = dis
                nearest_sat = satellite
    return nearest_sat


def get_state(current_sat_id, target_sat_id, constellation_name, sh, t):
    """定义状态：(当前卫星ID, 目标卫星ID, 链路延迟, 链路负载, 壳层名)"""
    # 从项目H5文件读取延迟矩阵（与最短路径算法路径一致）
    h5_path = f"../../../data/XML_constellation/{constellation_name}.h5"
    with h5py.File(h5_path, "r") as f:

        delay_matrix = np.array(f["delay"][sh.shell_name][f"timeslot{t}"]).tolist()

    # 提取当前卫星的有效邻居（延迟>0表示链路存在）
    neighbors = [sat_id for sat_id in range(1, len(delay_matrix))
                 if delay_matrix[current_sat_id][sat_id] > 0 and sat_id != current_sat_id]

    # 链路延迟（从H5矩阵获取，确保与最短路径数据一致）
    link_delays = {sat_id: delay_matrix[current_sat_id][sat_id] for sat_id in neighbors}
    # 链路负载（简化版，可替换为项目实际负载计算接口）
    link_loads = {sat_id: np.random.uniform(0.3, 0.8) for sat_id in neighbors}  # 模拟30%-80%负载

    # 状态需可哈希（用tuple存储），确保能作为Q表的key
    return (
        current_sat_id,
        target_sat_id,
        tuple(sorted(link_delays.items())),  # 排序保证状态一致性
        tuple(sorted(link_loads.items())),
        sh.shell_name
    )


def get_valid_actions(state):
    """定义有效动作：负载<90%的邻居卫星（带"satellite_"前缀）"""
    current_sat_id, target_sat_id, link_delays, link_loads, _ = state
    valid_actions = []
    load_dict = dict(link_loads)

    for sat_id, _ in link_delays:
        if load_dict.get(sat_id, 0) < 0.9:  # 过滤高负载链路
            valid_actions.append(f"satellite_{sat_id}")

    # 到达目标卫星时添加终止动作
    if current_sat_id == target_sat_id:
        valid_actions.append("terminate")
    return valid_actions


def choose_action(state):
    """ε-贪婪策略：10%探索，90%利用"""
    valid_actions = list(Q[state].keys())
    if not valid_actions:
        return None
    # 10%概率随机选择（探索新路径），90%概率选择Q值最大的动作（利用最优路径）
    if np.random.uniform(0, 1) < 0.1:
        return np.random.choice(valid_actions)
    else:
        return max(valid_actions, key=lambda a: Q[state][a])


def calculate_reward(action, state, next_state, t, sh):
    """奖励函数：最小化延迟 + 负载均衡 + 目标达成"""
    current_sat_id, target_sat_id, link_delays, link_loads, _ = state
    reward = 0.0
    delay_dict = dict(link_delays)
    load_dict = dict(link_loads)

    if action != "terminate":
        sat_id = int(action.split("_")[1])
        # 1. 延迟惩罚：延迟越大，奖励越小（核心优化目标）
        reward -= delay_dict.get(sat_id, 0) * 0.1  # 延迟权重0.1，避免数值过大
        # 2. 负载惩罚：负载>70%时扣分，促进负载均衡
        if load_dict.get(sat_id, 0) > 0.7:
            reward -= (load_dict[sat_id] - 0.7) * 10  # 高负载惩罚权重10
        # 3. 链路稳定性奖励：基于轨道周期，奖励存续时间长的链路
        orbit_cycle = sh.orbit_cycle  # 从壳层获取轨道周期（如Starlink 5730秒）
        stability_reward = orbit_cycle / 1000  # 稳定性奖励（单位：秒/1000）
        reward += stability_reward * 0.05
    else:
        # 4. 目标达成奖励：到达目标卫星时给予大额正向奖励
        reward += 100

    return reward


def update_q_table(state, action, reward, next_state):
    """Q值更新公式：Q(s,a) = Q(s,a) + α[r + γ*maxQ(s',a') - Q(s,a)]"""
    alpha = 0.1  # 学习率（控制更新幅度）
    gamma = 0.9  # 折扣因子（控制未来奖励权重）
    # 下一状态的最大Q值（未来奖励）
    future_max_q = max(Q[next_state].values()) if (next_state in Q and Q[next_state]) else 0.0
    # 更新当前状态-动作对的Q值
    Q[state][action] = Q[state][action] + alpha * (reward + gamma * future_max_q - Q[state][action])