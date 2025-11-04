'''
作者：yunanhou

日期：2023年8月24日

功能：使用最短路径算法计算从源点到目标点的路径
'''
import numpy as np
import networkx as nx
from math import radians, cos, sin, asin, sqrt
import h5py


# 功能：计算地面站与卫星之间的距离（计算结果考虑地球曲率），返回值单位为千米
def distance_between_satellite_and_user(groundstation, satellite, t):
    longitude1 = groundstation.longitude  # 地面站经度
    latitude1 = groundstation.latitude    # 地面站纬度
    longitude2 = satellite.longitude[t-1] # 卫星在t时刻的经度
    latitude2 = satellite.latitude[t-1]   # 卫星在t时刻的纬度
    # 将经纬度转换为弧度
    longitude1, latitude1, longitude2, latitude2 = map(radians, [float(longitude1), float(latitude1),
                                                                 float(longitude2), float(latitude2)])
    dlon = longitude2 - longitude1  # 经度差
    dlat = latitude2 - latitude1    # 纬度差
    # 哈弗辛公式计算距离
    a = sin(dlat/2)**2 + cos(latitude1) * cos(latitude2) * sin(dlon/2)** 2
    distance = 2 * asin(sqrt(a)) * 6371.0 * 1000  # 地球平均半径为6371千米
    # 将结果转换为千米并保留三位小数
    distance = np.round(distance / 1000, 3)
    return distance


# 参数说明：
# constellation_name：星座名称，参数类型为字符串，例如"Starlink"
# source：源地面站
# target：目标地面站
# t：某个时隙（时间片）
# sh：壳层类对象，表示星座中的一个壳层
def shortest_path(constellation_name, source, target, sh, t):
    file_path = "../../../data/XML_constellation/" + constellation_name + ".h5"  # h5文件路径和名称
    # 读取星座constellation在t时刻壳层的延迟矩阵
    with h5py.File(file_path, 'r') as file:
        # 访问已存在的一级子组delay组
        shell_group = file["delay"][sh.shell_name]
        print(f"{sh.shell_name}下的所有时隙键：{list(shell_group.keys())}")
        # 检查timeslot3是否在列表中
        target_key = f"timeslot{t}"
        if target_key not in shell_group:
            print(f"错误：{sh.shell_name}中不存在{target_key}")
        delay_group = file['delay']
        # 访问已存在的二级子组'shell'+str(count)子组
        current_shell_group = delay_group[sh.shell_name]
        # 读取数据集
        delay = np.array(current_shell_group['timeslot' + str(t)]).tolist()

    # 寻找距离源地面站最近的卫星
    nearest_satellite_to_source_groundstation = None  # 距离源地面站最近的卫星
    satellite_to_source_groundstation_distance = float('inf')  # 初始化到源基站的最近距离为无穷大

    # 寻找距离目标地面站最近的卫星
    nearest_satellite_to_target_groundstation = None  # 距离目标地面站最近的卫星
    satellite_to_target_groundstation_distance = float('inf')  # 初始化到目标基站的最近距离为无穷大

    # 遍历sh层壳中的每颗卫星
    for orbit in sh.orbits:
        for satellite in orbit.satellites:
            # 计算当前遍历的卫星与源地面站的距离
            dis1 = distance_between_satellite_and_user(source, satellite, t)
            # 计算当前遍历的卫星与目标地面站的距离
            dis2 = distance_between_satellite_and_user(target, satellite, t)

            if dis1 < satellite_to_source_groundstation_distance:
                satellite_to_source_groundstation_distance = dis1
                nearest_satellite_to_source_groundstation = satellite
            if dis2 < satellite_to_target_groundstation_distance:
                satellite_to_target_groundstation_distance = dis2
                nearest_satellite_to_target_groundstation = satellite

    # 上述for循环结束后，变量nearest_satellite_to_source_groundstation表示距离源地面站最近的卫星，
    # 变量nearest_satellite_to_target_groundstation表示距离目标地面站最近的卫星。

    # 创建一个名为G的图对象，初始为空，没有节点和边
    G = nx.Graph()
    satellite_nodes = []
    for i in range(1, len(delay), 1):
        satellite_nodes.append("satellite_" + str(i))
    G.add_nodes_from(satellite_nodes)  # 向图中添加节点

    satellite_edges = []
    edge_weights = []
    for i in range(1, len(delay), 1):
        for j in range(i + 1, len(delay), 1):
            if delay[i][j] > 0:
                satellite_edges.append(("satellite_" + str(i), "satellite_" + str(j), delay[i][j]))
                edge_weights.append(delay[i][j])
    # 向图中添加边，边的权重为延迟矩阵中的值
    G.add_weighted_edges_from(satellite_edges)

    # 起始路由卫星的编号
    start_satellite = "satellite_" + str(nearest_satellite_to_source_groundstation.id)
    # 终止路由卫星的编号
    end_satellite = "satellite_" + str(nearest_satellite_to_target_groundstation.id)

    # 寻找最短路径
    minimum_path = nx.dijkstra_path(G, source=start_satellite, target=end_satellite)

    return minimum_path