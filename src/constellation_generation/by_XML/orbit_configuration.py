'''
作者：yunanhou

日期：2023/08/26

功能：此脚本定义了生成轨道的函数。函数的传入参数是一个壳层对象sh，无返回值。
'''
import math
from skyfield.api import load, wgs84, EarthSatellite
from datetime import datetime
from sgp4.api import Satrec, WGS72
import numpy as np
import pandas as pd
import src.XML_constellation.constellation_entity.orbit as ORBIT
import src.XML_constellation.constellation_entity.satellite as SATELLITE



# 参数：
# sh：要生成轨道的壳层类对象
# dT：星座卫星位置的更新频率
def orbit_configuration(sh , dT):
    a = 6371.0 + sh.altitude  # 卫星轨道半长轴，单位：千米
    inc = sh.inclination  # 轨道倾角，单位为°
    ecc = 0  # 轨道偏心率
    # 轨道近地点幅角。当偏心率ecc=0时，轨道为标准圆形，近地点与升交点重合，此时近地点幅角为0。
    argp = 0
    # 生成卫星轨道的升交点赤经。sh层壳中的轨道数量即为升交点赤经列表的长度。
    raan = []
    if inc > 80 and inc < 100:
        raan = [i * (180.0/sh.number_of_orbits) for i in range(sh.number_of_orbits)]
    else:
        raan = [i * (360.0/sh.number_of_orbits) for i in range(sh.number_of_orbits)]
    # 生成同一轨道上相邻两颗卫星的夹角
    meanAnomaly1 = [i * (360.0/sh.number_of_satellite_per_orbit) for i in range(sh.number_of_satellite_per_orbit)]
    ts = load.timescale()
    since = datetime(1949, 12, 31, 0, 0, 0)
    start = datetime(2023, 10, 1, 0, 0, 0)
    epoch = (start - since).days  # 历元，表示since和start两个日期之间的天数
    inc = inc * 2 * np.pi / 360  # 轨道倾角（弧度）
    # 地球引力常数，等于地球质量乘以万有引力常数
    GM = 3.9860044e14
    # 地球半径（米）
    R = 6371393
    altitude = sh.altitude * 1000  # 轨道高度（米）
    mean_motion = np.sqrt(GM / (R + altitude) ** 3) * 60  # 卫星平均角速度
    num_of_orbit = sh.number_of_orbits  # 轨道数量
    sat_per_orbit = sh.number_of_satellite_per_orbit  # 每轨道卫星数量
    num_of_sat = num_of_orbit * sat_per_orbit  # 卫星总数
    F = 1
    for i in range(1 , sh.number_of_orbits+1, 1):
        orbit = ORBIT.orbit(a=a, ecc=ecc, inc=inc, raan=raan[i - 1], argp = argp)
        for j in range(1 , sh.number_of_satellite_per_orbit+1 , 1):
            # 在此处生成每颗卫星……生成卫星后，将每颗卫星添加到轨道对象的satellites属性中。
            nu = meanAnomaly1[j-1]  # 卫星的真近点角
            satrec = Satrec()
            satrec.sgp4init(
                WGS72,  # 坐标系
                'i',  # 'a' = 旧AFSPC模式，'i' = 改进模式
                i * sat_per_orbit + j,  # 卫星编号
                epoch,  # 历元：自1949年12月31日00:00世界时起的天数
                2.8098e-05,  # 阻力系数（/地球半径）
                6.969196665e-13,  # 弹道系数（转/天）
                0.0,  # 平均角速度二阶导数（转/天³）
                0.0,  # 偏心率
                0.0,  # 近地点幅角（弧度）
                inc,  # 倾角（弧度）
                math.radians(nu),  # 平近点角（弧度）
                mean_motion,  # 平均角速度（弧度/分钟）
                math.radians(raan[i-1]),  # 升交点赤经（弧度）
            )
            sat = EarthSatellite.from_satrec(satrec, ts)  # 生成卫星对象
            cycle = sh.orbit_cycle  # 该壳层的轨道周期（秒）
            # 包含cycle秒内时间戳的列表，每dT秒生成一个时间戳
            t_ts = ts.utc(2023, 10, 1, 0, 0, range(0 , cycle , dT))
            geocentric = sat.at(t_ts)
            satellite_position = pd.DataFrame()
            subpoint = wgs84.subpoint(geocentric)
            satellite_position['latitude'] = subpoint.latitude.degrees
            satellite_position['longitude'] = subpoint.longitude.degrees
            satellite_position['altitude'] = subpoint.elevation.km
            satellite = SATELLITE.satellite(nu=nu, orbit=orbit, true_satellite = sat)
            satellite.longitude = list(satellite_position['longitude'].values.tolist())
            satellite.latitude = list(satellite_position['latitude'].values.tolist())
            satellite.altitude = list(satellite_position['altitude'].values.tolist())
            orbit.satellites.append(satellite)
        sh.orbits.append(orbit)