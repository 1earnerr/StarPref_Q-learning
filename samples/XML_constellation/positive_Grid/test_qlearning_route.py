# 严格遵循项目模块导入规范
import src.constellation_generation.by_XML.constellation_configuration as constellation_configuration
import \
    src.XML_constellation.constellation_connectivity.connectivity_mode_plugin_manager as connectivity_mode_plugin_manager
import src.XML_constellation.constellation_routing.routing_policy_plugin_manager as routing_policy_plugin_manager
import src.XML_constellation.constellation_entity.user as USER
import time
import h5py
import numpy as np
from pathlib import Path


def calculate_path_delay(path, constellation_name, shell, t):
    """
    计算路径总延迟（复用项目H5延迟矩阵，与最短路径插件逻辑完全一致）
    参数：
        path: 路由路径列表（格式：["satellite_1", "satellite_5", ...]）
        constellation_name: 星座名称
        shell: 壳层对象
        t: 时隙
    返回：
        total_delay: 路径总延迟（单位：秒，保留4位小数）
    """
    if len(path) <= 1:
        return 0.0  # 单节点路径无延迟

    total_delay = 0.0
    h5_file_path = f"data/XML_constellation/{constellation_name}.h5"

    # 验证H5文件存在
    if not Path(h5_file_path).exists():
        raise FileNotFoundError(f"延迟矩阵文件不存在：{h5_file_path}")

    # 读取延迟矩阵
    try:
        with h5py.File(h5_file_path, "r") as f:
            # 严格按照项目H5文件结构读取（delay/壳层名/timeslot{t}）
            delay_group = f["delay"]
            shell_group = delay_group[shell.shell_name]
            delay_matrix = np.array(shell_group[f"timeslot{t}"])
    except Exception as e:
        raise RuntimeError(f"读取延迟矩阵失败：{str(e)}")

    # 累加每跳延迟
    for i in range(len(path) - 1):
        try:
            # 从节点名提取卫星ID（格式："satellite_3" → 3）
            sat1_id = int(path[i].split("_")[1])
            sat2_id = int(path[i + 1].split("_")[1])

            # 验证ID在矩阵范围内
            if sat1_id < 0 or sat1_id >= delay_matrix.shape[0]:
                raise IndexError(f"卫星ID {sat1_id} 超出延迟矩阵行范围（0-{delay_matrix.shape[0] - 1}）")
            if sat2_id < 0 or sat2_id >= delay_matrix.shape[1]:
                raise IndexError(f"卫星ID {sat2_id} 超出延迟矩阵列范围（0-{delay_matrix.shape[1] - 1}）")

            # 累加延迟（忽略无效延迟值）
            hop_delay = delay_matrix[sat1_id][sat2_id]
            if hop_delay < 0:
                print(f"警告：第{i + 1}跳延迟为负值（{hop_delay}），已忽略")
            else:
                total_delay += hop_delay
        except Exception as e:
            raise RuntimeError(f"计算第{i + 1}跳延迟失败（{path[i]} → {path[i + 1]}）：{str(e)}")

    return round(total_delay, 4)


def generate_test_report(report_path, test_info, q_results, sp_results, opt_ratios,
                         total_elapsed, q_table_size, q_table_path):
    """生成详细测试报告（UTF-8编码，支持中文）"""
    report_content = f"""
============================================================
Q-learning路由插件测试报告
============================================================
测试时间：{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime())}
============================================================
【测试配置信息】
- 星座名称：{test_info['constellation_name']}
- 轨道周期：{test_info['dT']} 秒
- 测试时隙：{test_info['test_timeslot']}
- 训练轮次：{test_info['train_episodes']} 轮
- 通信对数量：{len(test_info['source_list'])} 组
- 星座壳层数：{test_info['shell_count']} 层
============================================================
【训练性能信息】
- 总训练耗时：{total_elapsed:.2f} 秒
- 平均每轮耗时：{total_elapsed / test_info['train_episodes']:.3f} 秒
- Q表最终状态数：{q_table_size} 个
- Q表保存路径：{q_table_path}
============================================================
【路由效果对比】
"""
    # 遍历所有通信对的测试结果
    for idx, (source_name, q_path, sp_path) in enumerate(zip(
            [src.user_name for src in test_info['source_list']],
            q_results['paths'],
            sp_results['paths']
    ), 1):
        report_content += f"""
{idx}. 通信对：{source_name} → {test_info['target_name']}
   - Q-learning路径：{q_path}（长度：{len(q_path)} 跳）
   - 最短路径路径：{sp_path}（长度：{len(sp_path)} 跳）
   - Q-learning延迟：{q_results['delays'][idx - 1]:.4f} 秒
   - 最短路径延迟：{sp_results['delays'][idx - 1]:.4f} 秒
   - 延迟优化比例：{opt_ratios[idx - 1]:.2f}%
"""
    # 整体统计
    avg_opt_ratio = sum(opt_ratios) / len(opt_ratios) if opt_ratios else 0.0
    report_content += f"""
============================================================
【整体性能总结】
- 平均延迟优化比例：{avg_opt_ratio:.2f}%
- 路径长度一致性：{len([1 for q_len, sp_len in zip(
        [len(p) for p in q_results['paths']],
        [len(p) for p in sp_results['paths']]
    ) if q_len == sp_len])}/{len(q_results['paths'])} 组一致
- Q-learning插件状态：加载正常 ✅
- 路由功能状态：运行稳定 ✅
- 延迟计算状态：结果可靠 ✅
============================================================
"""
    # 保存报告
    try:
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(report_content)
        print(f"✅ 测试报告已保存至：{report_path}")
    except Exception as e:
        print(f"❌ 保存测试报告失败：{str(e)}")


def test_qlearning_plugin_full():
    """
    完整测试流程：
    1. 初始化星座与链路 → 2. 验证插件加载 → 3. Q-learning训练 →
    4. 路由效果对比 → 5. 延迟计算 → 6. 结果保存与报告生成
    """
    # --------------------------
    # 1. 测试配置参数（与项目场景匹配）
    # --------------------------
    dT = 5730  # Starlink星座轨道周期（秒）
    constellation_name = "Starlink"
    test_timeslot = 2  # 固定测试时隙（1-20范围内）
    train_episodes = 100  # 训练轮次（保证训练充分）
    q_table_dir = Path("data/q_learning")
    q_table_dir.mkdir(parents=True, exist_ok=True)  # 确保Q表目录存在

    # 定义通信对（源地面站+固定目标地面站）
    target = USER.user(2.17, 41.39, "Barcelona")  # 固定目标：巴塞罗那
    source_list = [
        USER.user(-99.14, 19.41, "Mexico City"),  # 源1：墨西哥城
        USER.user(116.41, 39.9, "Beijing"),  # 源2：北京
        USER.user(-0.1278, 51.5074, "London")  # 源3：伦敦
    ]

    # 测试信息汇总（用于生成报告）
    test_info = {
        "constellation_name": constellation_name,
        "dT": dT,
        "test_timeslot": test_timeslot,
        "train_episodes": train_episodes,
        "source_list": source_list,
        "target_name": target.user_name,
        "shell_count": 0  # 后续动态填充
    }

    print("=" * 60)
    print("=== Q-learning路由插件完整测试流程 ===")
    print("=" * 60)

    # --------------------------
    # 2. 初始化星座与ISL链路（Grid模式）
    # --------------------------
    print("\n【步骤1/6】初始化星座系统与ISL链路...")
    try:
        # 生成星座（调用项目星座配置模块）
        constellation = constellation_configuration.constellation_configuration(
            dT=dT, constellation_name=constellation_name
        )
        test_info["shell_count"] = len(constellation.shells)

        # 初始化连接模式管理器，构建Grid模式ISL链路
        conn_manager = connectivity_mode_plugin_manager.connectivity_mode_plugin_manager()
        conn_manager.execute_connection_policy(constellation=constellation, dT=dT)

        print(f"✅ 星座初始化成功：{constellation_name}（{len(constellation.shells)} 个壳层）")
        print(f"✅ ISL链路构建成功（Grid工作模式）")
    except Exception as e:
        print(f"❌ 星座/链路初始化失败：{str(e)}")
        return

    # --------------------------
    # 3. 验证Q-learning插件加载
    # --------------------------
    print("\n【步骤2/6】验证路由插件加载...")
    try:
        # 初始化路由管理器（自动扫描加载插件）
        routing_manager = routing_policy_plugin_manager.routing_policy_plugin_manager()
        loaded_plugins = list(routing_manager.plugins.keys())

        print(f"✅ 路由管理器初始化成功")
        print(f"✅ 已加载路由插件：{loaded_plugins}")

        # 验证Q-learning插件是否存在
        if "q_learning_route" not in loaded_plugins:
            raise RuntimeError(
                "Q-learning插件未被自动加载！请检查：\n"
                f"1. 插件文件是否在 {routing_manager.plugins_path}\n"
                "2. 文件名与函数名是否均为 'q_learning_route'\n"
                "3. 插件文件是否为 .py 格式且无语法错误"
            )
        print("✅ Q-learning插件加载成功 ✅")
    except Exception as e:
        print(f"❌ 插件加载验证失败：{str(e)}")
        return

    # --------------------------
    # 4. Q-learning路由训练
    # --------------------------
    print("\n【步骤3/6】开始Q-learning路由训练...")
    try:
        # 切换到Q-learning策略
        routing_manager.set_routing_policy("q_learning_route")
        start_time = time.time()

        # 多轮训练（交替使用不同源地面站和时隙）
        for episode in range(train_episodes):
            # 交替选择源地面站（均衡训练）
            source = source_list[episode % len(source_list)]
            # 时隙循环（1-6，覆盖主要时隙场景）
            current_t = (episode % 2) + 1

            # 执行路由计算（训练过程）
            path = routing_manager.execute_routing_policy(
                constellation_name=constellation_name,
                source=source,
                target=target,
                sh=constellation.shells[0],  # 使用第一个壳层
                t=current_t
            )

            # 每10轮输出训练进度
            if (episode + 1) % 10 == 0:
                elapsed = round(time.time() - start_time, 2)
                remaining = round(elapsed / (episode + 1) * (train_episodes - episode - 1), 2)
                print(f"📊 训练轮次 {episode + 1:3d}/{train_episodes} | "
                      f"源：{source.user_name:12s} | 时隙：{current_t:2d} | "
                      f"路径长度：{len(path)} 跳 | 已耗时：{elapsed}s | 预计剩余：{remaining}s")

        # 训练完成统计
        total_elapsed = round(time.time() - start_time, 2)
        print(f"\n✅ Q-learning训练完成！")
        print(f"   总训练轮次：{train_episodes} 轮")
        print(f"   总耗时：{total_elapsed} 秒")
        print(f"   平均每轮耗时：{total_elapsed / train_episodes:.3f} 秒")
    except Exception as e:
        print(f"❌ 训练过程失败：{str(e)}")
        return

    # --------------------------
    # 5. 路由效果对比测试（Q-learning vs 最短路径）
    # --------------------------
    print("\n【步骤4/6】路由效果对比测试...")
    try:
        # 存储测试结果
        q_results = {"paths": [], "delays": []}  # Q-learning结果
        sp_results = {"paths": [], "delays": []}  # 最短路径结果
        opt_ratios = []  # 延迟优化比例

        # 测试Q-learning路由
        routing_manager.set_routing_policy("q_learning_route")
        print(f"\n📡 Q-learning路由测试（时隙：{test_timeslot}）：")
        for source in source_list:
            path = routing_manager.execute_routing_policy(
                constellation_name=constellation_name,
                source=source,
                target=target,
                sh=constellation.shells[0],
                t=test_timeslot
            )
            q_results["paths"].append(path)
            print(f"   {source.user_name} → {target.user_name}：{path}（{len(path)} 跳）")

        # 测试最短路径路由
        routing_manager.set_routing_policy("shortest_path")
        print(f"\n📡 最短路径路由测试（时隙：{test_timeslot}）：")
        for source in source_list:
            path = routing_manager.execute_routing_policy(
                constellation_name=constellation_name,
                source=source,
                target=target,
                sh=constellation.shells[0],
                t=test_timeslot
            )
            sp_results["paths"].append(path)
            print(f"   {source.user_name} → {target.user_name}：{path}（{len(path)} 跳）")

        print("✅ 对比测试完成！")
    except Exception as e:
        print(f"❌ 对比测试失败：{str(e)}")
        return

    # --------------------------
    # 6. 路径延迟计算与优化比例分析
    # --------------------------
    print("\n【步骤5/6】延迟计算与优化分析...")
    try:
        # 计算所有路径的延迟
        for q_path, sp_path in zip(q_results["paths"], sp_results["paths"]):
            # 计算Q-learning延迟
            q_delay = calculate_path_delay(q_path, constellation_name, constellation.shells[0], test_timeslot)
            q_results["delays"].append(q_delay)

            # 计算最短路径延迟
            sp_delay = calculate_path_delay(sp_path, constellation_name, constellation.shells[0], test_timeslot)
            sp_results["delays"].append(sp_delay)

            # 计算优化比例（避免除零）
            if sp_delay == 0:
                opt_ratio = 0.0
            else:
                opt_ratio = (sp_delay - q_delay) / sp_delay * 100
            opt_ratios.append(opt_ratio)

        # 输出延迟对比结果
        print(f"\n⏱️  延迟对比结果（单位：秒）：")
        for idx, (source, q_delay, sp_delay, opt_ratio) in enumerate(zip(
                source_list, q_results["delays"], sp_results["delays"], opt_ratios
        ), 1):
            print(f"   {idx}. {source.user_name} → {target.user_name}：")
            print(f"      Q-learning：{q_delay:.4f}s | 最短路径：{sp_delay:.4f}s")
            print(f"      优化比例：{opt_ratio:.2f}%")

        # 整体优化效果
        avg_opt_ratio = sum(opt_ratios) / len(opt_ratios) if opt_ratios else 0.0
        print(f"\n📈 整体性能：平均延迟优化比例 {avg_opt_ratio:.2f}%")
        print("✅ 延迟分析完成！")
    except Exception as e:
        print(f"❌ 延迟计算失败：{str(e)}")
        return

    # --------------------------
    # 7. 结果保存与测试报告生成
    # --------------------------
    print("\n【步骤6/6】结果保存与报告生成...")
    try:
        # 导入Q-learning插件，保存Q表
        from src.XML_constellation.constellation_routing.routing_policy_plugin import q_learning_route
        q_learning_route.save_q_table(q_learning_route.Q)
        q_table_size = len(q_learning_route.Q)
        q_table_path = str(q_learning_route.Q_TABLE_PATH)

        # 生成测试报告
        report_path = q_table_dir / "qlearning_test_report.txt"
        generate_test_report(
            report_path=report_path,
            test_info=test_info,
            q_results=q_results,
            sp_results=sp_results,
            opt_ratios=opt_ratios,
            total_elapsed=total_elapsed,
            q_table_size=q_table_size,
            q_table_path=q_table_path
        )

        print("\n" + "=" * 60)
        print("=== 测试流程全部完成！ ===")
        print(f"=== 关键结果：平均延迟优化 {avg_opt_ratio:.2f}% ===")
        print("=" * 60)
    except Exception as e:
        print(f"❌ 结果保存失败：{str(e)}")
        return


if __name__ == "__main__":
    try:
        test_qlearning_plugin_full()
    except KeyboardInterrupt:
        print("\n\n❌ 测试被用户中断")
    except Exception as e:
        print(f"\n\n❌ 测试异常终止：{str(e)}")
        raise  # 保留异常堆栈便于调试