'''
作者：yunanhou

日期：2023/08/25

功能：此脚本定义了星座配置信息函数，包括星座名称、壳层数、卫星数量、轨道数量、倾角、轨道高度等。
     该函数的作用是读取config/constellation_generation/<星座名称>.xml配置文件的数据
'''
import os
import h5py
import src.XML_constellation.constellation_entity.shell as shell
import src.constellation_generation.by_XML.orbit_configuration as orbit_configuration
import xml.etree.ElementTree as ET
import src.XML_constellation.constellation_entity.constellation as CONSTELLATION


def xml_to_dict(element):
    if len(element) == 0:
        return element.text
    result = {}
    for child in element:
        child_data = xml_to_dict(child)
        if child.tag in result:
            if type(result[child.tag]) is list:
                result[child.tag].append(child_data)
            else:
                result[child.tag] = [result[child.tag], child_data]
        else:
            result[child.tag] = child_data
    return result

def read_xml_file(file_path):
    tree = ET.parse(file_path)
    root = tree.getroot()
    return {root.tag: xml_to_dict(root)}



# 参数：
# dT：时间片，时间片t从1开始计算
# constellation_name：要生成的星座名称，用于读取xml配置文件
def constellation_configuration(dT , constellation_name):
    # 星座配置信息文件.xml文件的路径
    xml_file_path = "../../../config/XML_constellation/" + constellation_name + ".xml"
    # 读取星座配置信息
    constellation_configuration_information = read_xml_file(xml_file_path)
    # 将字符串转换为int类型
    number_of_shells = int(constellation_configuration_information['constellation']['number_of_shells'])
    shells = []
    # 判断当前星座的延迟和卫星位置数据的.h5文件是否存在。如果存在，则删除该文件并创建一个空的.h5文件。
    # 如果不存在，则直接创建一个空的.h5文件。
    file_path = "data/XML_constellation/" + constellation_name + ".h5"
    os.makedirs(os.path.dirname(file_path), exist_ok=True)
    if os.path.exists(file_path):
        # 如果.h5文件存在，删除该文件
        os.remove(file_path)
    # 创建新的空.h5文件
    with h5py.File(file_path, 'w') as file:
        # 创建position组
        position = file.create_group('position')
        # 在position组内创建多个shell子组。例如，shell1子组表示第一层壳，shell2子组表示第二层壳等。
        for count in range(1, number_of_shells + 1, 1):
            position.create_group('shell' + str(count))
    for count in range(1 , number_of_shells+1 , 1):
        altitude = int(constellation_configuration_information['constellation']['shell'+str(count)]['altitude'])
        orbit_cycle = int(constellation_configuration_information['constellation']['shell'+str(count)]['orbit_cycle'])
        inclination = float(constellation_configuration_information['constellation']['shell'+str(count)]['inclination'])
        phase_shift = int(constellation_configuration_information['constellation']['shell'+str(count)]['phase_shift'])
        number_of_orbit = int(constellation_configuration_information['constellation']['shell'+str(count)]['number_of_orbit'])
        number_of_satellite_per_orbit = int(constellation_configuration_information['constellation']['shell'+str(count)]
                                            ['number_of_satellite_per_orbit'])
        shell_name = "shell" + str(count)
        sh = shell.shell(altitude=altitude, number_of_satellites=number_of_orbit * number_of_satellite_per_orbit,
                         number_of_orbits=number_of_orbit, inclination=inclination, orbit_cycle=orbit_cycle,
                         number_of_satellite_per_orbit=number_of_satellite_per_orbit, phase_shift=phase_shift, shell_name = shell_name)
        # sh层的基本属性已配置完成。现在生成sh层的轨道。
        orbit_configuration.orbit_configuration(sh, dT)
        # sh层中的所有轨道和卫星已配置完成。现在设置每个卫星的编号。编号从1开始。
        # sh层壳包含的卫星总数
        number_of_satellites_in_sh = sh.number_of_satellites
        # sh层壳包含的轨道总数
        number_of_orbits_in_sh = sh.number_of_orbits
        # 在sh层壳中，每个轨道包含的卫星数量
        number_of_satellites_per_orbit = (int)(
            number_of_satellites_in_sh / number_of_orbits_in_sh)
        # 为sh层中的每个卫星编号，即修改卫星对象的id属性
        # 逐层遍历每个轨道，orbit_index从1开始
        for orbit_index in range(1, number_of_orbits_in_sh + 1, 1):
            # 遍历每个轨道中的卫星，satellite_index从1开始
            for satellite_index in range(1, number_of_satellites_per_orbit + 1, 1):
                satellite = sh.orbits[orbit_index - 1].satellites[satellite_index - 1]  # 获取卫星对象
                # 设置当前卫星的ID编号
                satellite.id = (orbit_index - 1) * number_of_satellites_per_orbit + satellite_index
        # 将当前壳层sh添加到星座中
        shells.append(sh)
        # 将当前壳层sh中所有卫星的经度、纬度、高度等位置信息写入文件并保存
        for tt in range(1 , (int)(sh.orbit_cycle / dT)+2 , 1):
            # 此列表用于存储当前壳层所有卫星的位置信息，是一个二维列表。每个元素是一个一维列表，
            # 每个一维列表包含三个元素，分别表示一颗卫星的经度、纬度和高度。
            satellite_position = []
            for orbit in sh.orbits:
                for sat in orbit.satellites:
                    satellite_position.append([str(sat.longitude[tt-1]) , str(sat.latitude[tt-1]) , str(sat.altitude[tt-1])])
            with h5py.File(file_path, 'a') as file:
                # 访问已存在的一级子组position组
                position = file['position']
                # 访问已存在的二级子组'shell'+str(count)子组
                current_shell_group = position['shell' + str(count)]
                # 在current_shell_group子组中创建新的数据集
                current_shell_group.create_dataset('timeslot' + str(tt) , data = satellite_position)
    # 所有壳层、轨道和卫星都已初始化完成，生成目标星座并返回。
    target_constellation = CONSTELLATION.constellation(constellation_name=constellation_name, number_of_shells=
                                number_of_shells, shells=shells)
    return target_constellation

