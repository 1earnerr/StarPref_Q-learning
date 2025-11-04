'''
作者：yunanhou
日期：2023/11/15
功能：星座路由策略插件管理器用于管理所有星座路由策略模型。
      编写一个星座路由策略插件管理器，将所有路由策略作为插件存储，例如
      最短路径路由、最少跳数路由等模型。如果用户想要实现自己的路由模型，
      只需自行编写脚本并放在指定位置即可。这样就形成了一个统一的接口来管理
      所有路由策略模型，而这个接口就是星座路由模型插件的管理功能。路由器将
      每个路由模型视为一个插件，用户可以根据需要实现和使用。每个路由策略都
      基于插件，为路由策略定义了统一的接口，并实现了三种方法：最短路径路由、
      次短路径路由和最少跳数路由。如果将来想要模拟其他路由策略，只需按照接口
      规范编写自己的脚本即可。所有星座路由策略模型插件位于
      src/constellation_routing/routing_policy_plugin目录下。要实现新的
      星座路由策略模型，用户只需按照约定的接口规范编写自己的工具包并放在该路径下。
'''
import os
import importlib


class routing_policy_plugin_manager:
    def __init__(self):
        # 星座路由策略模型插件字典，存储本项目中所有的星座路由模型插件
        # 字典的键为路由模型的函数名，值为路由模型对应的函数
        self.plugins = {}
        # 以下代码块用于遍历src/constellation_routing/routing_policy_plugin文件夹，
        # 该文件夹存储所有路由模型的py文件

        # 遍历该文件夹，获取所有路由模型插件的名称并存储在self.plugins集合中
        package_name = "src.XML_constellation.constellation_routing.routing_policy_plugin"
        plugins_path = os.path.join("../../../", package_name.replace(".", os.path.sep))  # 插件所在路径
        for plugin_name in os.listdir(plugins_path):
            if plugin_name.endswith(".py"):
                plugin_name = plugin_name[:-3]  # 移除文件扩展名".py"
                plugin = importlib.import_module(package_name + "." + plugin_name)
                if hasattr(plugin, plugin_name) and callable(getattr(plugin, plugin_name)):
                    function = getattr(plugin, plugin_name)
                    self.plugins[plugin_name] = function
        # 设置当前路由策略模型插件管理器使用的路由模式，默认使用最短路径路由模型
        self.current_routing_policy = "shortest_path"

    # 切换路由策略
    # 参数：
    # plugin_name：新路由策略的名称
    def set_routing_policy(self, plugin_name):
        self.current_routing_policy = plugin_name  # 将当前路由策略设置为指定模型
        # print("\t\t\t当前星座路由策略已切换为" + plugin_name)

    # 功能：实现相应的路由策略
    # 参数：
    # constellation_name：星座名称，参数类型为字符串，例如"Starlink"
    # source：源地面站
    # target：目标地面站
    # t：某个时隙（时间片）
    # sh：shell类对象，表示星座中的一个壳层
    def execute_routing_policy(self, constellation_name, source, target, sh, t=1):
        function = self.plugins[self.current_routing_policy]
        target_routing_path = function(constellation_name, source, target, sh, t)
        return target_routing_path
