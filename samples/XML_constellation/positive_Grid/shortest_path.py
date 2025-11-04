'''
作者：yunanhou
日期：2023/11/11
功能：星座+网格工作模式下两个地点间的最短路径路由测试用例
'''

import src.constellation_generation.by_XML.constellation_configuration as constellation_configuration
import src.XML_constellation.constellation_connectivity.connectivity_mode_plugin_manager as connectivity_mode_plugin_manager
import src.XML_constellation.constellation_routing.routing_policy_plugin_manager as routing_policy_plugin_manager
import src.XML_constellation.constellation_entity.user as USER

# 星座+网格工作模式下两个地点间的最短路径路由测试用例
def shortest_path():
    dT = 5730
    constellation_name = "Starlink"
    # 通信对的源节点
    source = USER.user(-99.14, 19.41, "Mexico City")
    # 通信对的目标节点
    target = USER.user(2.17, 41.39, "Barcelona")
    # 生成星座
    constellation = constellation_configuration.constellation_configuration(dT,
                                                                            constellation_name=constellation_name)
    # 初始化连接模式插件管理器
    connectionModePluginManager = connectivity_mode_plugin_manager.connectivity_mode_plugin_manager()
    # 执行连接模式并在卫星间建立星间链路（ISLs）
    connectionModePluginManager.execute_connection_policy(constellation=constellation, dT=dT)
    # 初始化路由策略插件管理器
    routingPolicyPluginManager = routing_policy_plugin_manager.routing_policy_plugin_manager()
    # 执行路由策略
    minimum_path = routingPolicyPluginManager.execute_routing_policy(constellation.constellation_name, source, target,
                                              constellation.shells[0])

    print("\t\t\t从 ", source.user_name, " 到 ", target.user_name, " 的最短路径路由为 " , minimum_path)
    # 修改通信对的源节点
    source = USER.user(116.41, 39.9, "Beijing")

    minimum_path = routingPolicyPluginManager.execute_routing_policy(constellation.constellation_name, source, target,
                                              constellation.shells[0])
    print("\t\t\t从 ", source.user_name, " 到 ", target.user_name, " 的最短路径路由为 " , minimum_path)

if __name__ == "__main__":
    shortest_path()