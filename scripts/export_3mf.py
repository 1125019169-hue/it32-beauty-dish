# SPDX-License-Identifier: MIT
# Copyright (c) 2026 1125019169-hue
# 选中此文本，按 Option+P。按当前场景导出八件 3MF，墙层数 6。
# 保留三角网格与面材质，1 号黑色，2 号白色。末尾为 P3C 配置，不含机器指令。切片前请重新选择本机与耗材预设。
import bpy,datetime,json,zipfile
from pathlib import Path
def band(vertices,faces,z):
    # 仅细分穿过换色平面的三角面，复用相邻三角形的切点，不改变零件轮廓。
    result=[];cache={}
    def cross(i,j):
        key=tuple(sorted((i,j)))
        if key not in cache:
            a,b=(vertices[k] for k in key)
            t=(z-a[2])/(b[2]-a[2])
            cache[key]=len(vertices)
            vertices.append((a[0]+(b[0]-a[0])*t,a[1]+(b[1]-a[1])*t,z))
        return cache[key]
    for a,b,c,idx in faces:
        tri=[a,b,c]
        for color,sign in ((0,-1),(1,1)):
            poly=[]
            for i,j in zip(tri,tri[1:]+tri[:1]):
                x=(vertices[i][2]-z)*sign
                y=(vertices[j][2]-z)*sign
                if x>=0:poly.append(i)
                if x*y<0:poly.append(cross(i,j))
            for n in range(1,len(poly)-1):result.append((poly[0],poly[n],poly[n+1],color))
    return result

def export_dishes(out,profile):
    bpy.context.view_layer.update()
    dg=bpy.context.evaluated_depsgraph_get()
    objs={o.get('ID'):o for o in bpy.context.scene.objects if o.get('ID')}
    out.mkdir(parents=True,exist_ok=True)
    parts=[('ring','锁环'),('feeler','薄环'),('coupon','试配'),('socket','共用')]
    for side,nom in [('A','140'),('B','220')]:
        visible=[k for k,o in objs.items() if k and k.startswith(side+'star') and not o.hide_viewport]
        if len(visible)!=1: raise ValueError('每种口径应只启用一种臂数')
        parts.extend([(side+'dish',nom),(visible[0],nom)])
    for key,nom in parts:
        obj=objs[key]
        m=obj.evaluated_get(dg).data
        m.calc_loop_triangles()
        assert len(m.materials) in (1,2) and all(t.material_index in (0,1) for t in m.loop_triangles)
        low=min(v.co.z for v in m.vertices)
        size=max(v.co.x for v in m.vertices)*2
        title=f'iT32-V8-{nom}-碟体-内白外黑'
        if key=='feeler':title='iT32-V8-00-灯头试套环'
        if key=='ring':title='iT32-V8-02-滑动锁环-纯黑'
        if key=='coupon':title='iT32-V8-03-卡口试配环'
        if key=='socket':
            title='iT32-V8-01-共用灯头套筒-内白外黑'
        vertices=[(v.co.x,v.co.y,v.co.z-low) for v in m.vertices]
        faces=[(*t.vertices,t.material_index) for t in m.loop_triangles]
        if 'star' in key:
            title=f'iT32-V8-{nom}-反光盘-正黑背白'
            top=max(v.co.z for v in m.vertices)
            vertices=[(v.co.x,-v.co.y,top-v.co.z) for v in m.vertices]
            # 平放时沿侧边精确分色，黑色先打四层。非共面调参退回逐面配色。
            horizontal=[(t.normal.z,min(vertices[j][2] for j in t.vertices),max(vertices[j][2] for j in t.vertices)) for t in m.loop_triangles]
            zmax=max(high for nz,low1,high in horizontal if nz>.92)
            zmin=min(low1 for nz,low1,high in horizontal if nz<-.92)
            if zmax<.01 and zmin>1.12:
                faces=band(vertices,faces,.80)
        xml=['''<?xml version="1.0" encoding="UTF-8"?>
<model unit="millimeter" xml:lang="zh-CN" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" xmlns:m="http://schemas.microsoft.com/3dmanufacturing/material/2015/02">
<metadata name="Application">BambuStudio-02.09.02.65</metadata>
<metadata name="BambuStudio:3mfVersion">1</metadata>
<metadata name="Title">'''+title+'''</metadata>
<resources><m:colorgroup id="100"><m:color color="#141414FF"/><m:color color="#FFFFFFFF"/></m:colorgroup>
<object id="1" type="model" pid="100" pindex="0"><mesh><vertices>''']
        xml.extend('<vertex x="%.9g" y="%.9g" z="%.9g"/>'%v for v in vertices)
        xml.append('</vertices><triangles>')
        for a,b,c,i in faces:
            xml.append(f'<triangle v1="{a}" v2="{b}" v3="{c}" pid="100" p1="{i}" p2="{i}" p3="{i}" paint_color="{4+4*i}"/>')
        xml.append('</triangles></mesh></object><object id="2" type="model"><components><component objectid="1"/></components></object></resources><build><item objectid="2" transform="1 0 0 0 1 0 0 0 1 128 128 0" printable="1"/></build></model>')
        with zipfile.ZipFile(out/(title+'.3mf'),'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
            z.writestr('[Content_Types].xml','''<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/><Default Extension="config" ContentType="application/octet-stream"/></Types>''')
            z.writestr('_rels/.rels','''<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rel-1" Target="/3D/3dmodel.model" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>''')
            z.writestr('3D/3dmodel.model','\n'.join(xml))
            config=profile
            if key in ('feeler','ring'):
                import json
                settings=json.loads(profile)
                settings.update(enable_prime_tower='0')
                config=json.dumps(settings,ensure_ascii=False).encode()
            if key=='socket':
                import json
                settings=json.loads(profile)
                settings.update({'brim_width': '4', 'enable_support': '1', 'support_bottom_z_distance': '0.24', 'support_interface_top_layers': '3', 'support_object_xy_distance': '0.45', 'support_on_build_plate_only': '1', 'support_style': 'grid', 'support_top_z_distance': '0.24', 'support_type': 'normal(auto)', 'brim_type': 'outer_only', 'support_filament': '1', 'support_interface_filament': '1'})
                config=json.dumps(settings,ensure_ascii=False).encode()
            z.writestr('Metadata/project_settings.config',config)
            z.writestr('Metadata/model_settings.config',f'''<?xml version="1.0" encoding="UTF-8"?>
<config><object id="2"><metadata key="name" value="{title}"/><metadata key="extruder" value="1"/>
<part id="1" subtype="normal_part"><metadata key="name" value="{title}"/><metadata key="extruder" value="1"/>
<mesh_stat edges_fixed="0" degenerate_facets="0" facets_removed="0" facets_reversed="0" backwards_edges="0"/></part></object>
<plate><metadata key="plater_id" value="1"/><metadata key="plater_name" value="{size:.2f} mm"/><model_instance><metadata key="object_id" value="2"/><metadata key="instance_id" value="0"/><metadata key="identify_id" value="1"/></model_instance></plate>
<assemble><assemble_item object_id="2" instance_id="0" transform="1 0 0 0 1 0 0 0 1 128 128 0" offset="0 0 0"/></assemble></config>''')
    print(out)
    if not bpy.app.background:
        bpy.context.window_manager.popup_menu(lambda self,ctx:self.layout.label(text=str(out)),title='双色 3MF 已导出',icon='CHECKMARK')
# Material and process hints only. Select local machine presets before slicing.
profile = {
    "nozzle_diameter": [
        "0.4"
    ],
    "printer_variant": "0.4",
    "auxiliary_fan": "1",
    "best_object_pos": "0.5x0.5",
    "bed_temperature_formula": "by_highest_temp",
    "default_filament_profile": [
        "Bambu PLA Basic @BBL P3C"
    ],
    "default_print_profile": "0.20mm Standard @BBL P3C",
    "default_wipe_tower_pos": "1x0",
    "deretraction_speed": [
        "30",
        "30",
        "30"
    ],
    "extruder_clearance_height_to_lid": "187",
    "extruder_clearance_height_to_rod": "26",
    "extruder_clearance_max_radius": "92",
    "extruder_clearance_dist_to_rod": "56",
    "extruder_colour": [
        "#018001"
    ],
    "enable_long_retraction_when_cut": "2",
    "enable_pre_heating": "1",
    "extruder_height_gap": "0",
    "extruder_offset": [
        "0x0"
    ],
    "fan_direction": "left",
    "gcode_flavor": "marlin",
    "grab_length": [
        "0"
    ],
    "group_algo_with_time": "0",
    "extruder_max_nozzle_count": [
        "7"
    ],
    "handle_hotend_as_extruder": "1",
    "hotend_cooling_rate": [
        "2",
        "2",
        "2"
    ],
    "hotend_cooling_rate_on_rack": [
        "0.8",
        "0.8",
        "0.8"
    ],
    "hotend_heating_rate": [
        "7.5",
        "7.5",
        "7.5"
    ],
    "long_retractions_when_cut": [
        "0",
        "0",
        "0"
    ],
    "machine_load_filament_time": "15",
    "machine_max_acceleration_e": [
        "5000",
        "5000",
        "5000",
        "5000",
        "5000",
        "5000"
    ],
    "machine_max_acceleration_extruding": [
        "25000",
        "25000",
        "25000",
        "25000",
        "25000",
        "25000"
    ],
    "machine_max_acceleration_retracting": [
        "5000",
        "5000",
        "5000",
        "5000",
        "5000",
        "5000"
    ],
    "machine_max_acceleration_x": [
        "25000",
        "25000",
        "25000",
        "25000",
        "25000",
        "25000"
    ],
    "machine_max_acceleration_y": [
        "25000",
        "25000",
        "25000",
        "25000",
        "25000",
        "25000"
    ],
    "machine_max_acceleration_z": [
        "1000",
        "1000",
        "1000",
        "1000",
        "1000",
        "1000"
    ],
    "machine_max_force_Y": "0",
    "machine_bed_mass_Y": "0",
    "machine_max_printed_mass": "0",
    "machine_max_jerk_e": [
        "2.5",
        "2.5",
        "2.5",
        "2.5",
        "2.5",
        "2.5"
    ],
    "machine_max_jerk_x": [
        "9",
        "9",
        "9",
        "9",
        "9",
        "9"
    ],
    "machine_max_jerk_y": [
        "9",
        "9",
        "9",
        "9",
        "9",
        "9"
    ],
    "machine_max_jerk_z": [
        "1",
        "1",
        "1",
        "1",
        "1",
        "1"
    ],
    "machine_max_speed_e": [
        "30",
        "30",
        "30",
        "30",
        "30",
        "30"
    ],
    "machine_max_speed_x": [
        "1400",
        "1400",
        "1400",
        "1400",
        "1400",
        "1400"
    ],
    "machine_max_speed_y": [
        "1400",
        "1400",
        "1400",
        "1400",
        "1400",
        "1400"
    ],
    "machine_max_speed_z": [
        "35",
        "35",
        "35",
        "35",
        "35",
        "35"
    ],
    "machine_min_extruding_rate": [
        "0"
    ],
    "machine_min_travel_rate": [
        "0"
    ],
    "machine_prepare_compensation_time": "260",
    "machine_switch_extruder_time": "4",
    "machine_unload_filament_time": "28",
    "machine_hotend_change_time": "0",
    "master_extruder_id": "1",
    "max_layer_height": [
        "0.28"
    ],
    "min_layer_height": [
        "0.08"
    ],
    "nozzle_height": "4",
    "nozzle_flush_dataset": [
        "1",
        "2",
        "2"
    ],
    "print_in_clockwise": "0",
    "printable_height": "260",
    "printer_settings_id": "Bambu Lab P3C 0.4 nozzle",
    "printer_structure": "corexy",
    "printer_technology": "FFF",
    "retract_before_wipe": [
        "0%",
        "0%",
        "0%"
    ],
    "retract_length_toolchange": [
        "2",
        "2",
        "2"
    ],
    "retract_restart_extra": [
        "0",
        "0",
        "0"
    ],
    "retract_restart_extra_toolchange": [
        "0",
        "0",
        "0"
    ],
    "retract_when_changing_layer": [
        "1",
        "1",
        "1"
    ],
    "retraction_distances_when_cut": [
        "18",
        "18",
        "18"
    ],
    "retraction_length": [
        "0.8",
        "0.8",
        "0.8"
    ],
    "retraction_minimum_travel": [
        "1",
        "1",
        "1"
    ],
    "retraction_speed": [
        "30",
        "30",
        "30"
    ],
    "scan_first_layer": "0",
    "silent_mode": "0",
    "single_extruder_multi_material": "1",
    "support_air_filtration": "0",
    "support_cooling_filter": "0",
    "support_fast_purge_mode": "0",
    "cooling_filter_enabled": "0",
    "support_chamber_temp_control": "1",
    "support_object_skip_flush": "0",
    "wipe": [
        "1",
        "1",
        "1"
    ],
    "wrapping_exclude_area": [],
    "z_hop": [
        "0.4",
        "0.4",
        "0.4"
    ],
    "upward_compatible_machine": [
        "Bambu Lab H2S 0.4 nozzle",
        "Bambu Lab H2D 0.4 nozzle",
        "Bambu Lab H2D Pro 0.4 nozzle",
        "Bambu Lab H2C 0.4 nozzle",
        "Bambu Lab A2L 0.4 nozzle",
        "Bambu Lab H3C 0.4 nozzle"
    ],
    "bed_exclude_area": [],
    "default_nozzle_volume_type": [
        "Standard"
    ],
    "extruder_clearance_radius": "30",
    "extruder_printable_area": [],
    "extruder_printable_height": [],
    "extruder_type": [
        "Direct Drive"
    ],
    "extruder_variant_list": [
        "Direct Drive Standard,Direct Drive High Flow,Direct Drive TPU285"
    ],
    "head_wrap_detect_zone": [],
    "machine_max_acceleration_travel": [
        "9000",
        "9000",
        "9000",
        "9000",
        "9000",
        "9000"
    ],
    "nozzle_volume": [
        "125.9",
        "125.9",
        "125.9"
    ],
    "physical_extruder_map": [
        "0"
    ],
    "printable_area": [
        "0x0",
        "256x0",
        "256x256",
        "0x256"
    ],
    "printer_extruder_id": [
        "1",
        "1",
        "1"
    ],
    "printer_extruder_variant": [
        "Direct Drive Standard",
        "Direct Drive High Flow",
        "Direct Drive TPU285"
    ],
    "retract_lift_above": [
        "0",
        "0",
        "0"
    ],
    "retract_lift_below": [
        "339",
        "339",
        "339"
    ],
    "wipe_distance": [
        "2",
        "2",
        "2"
    ],
    "z_hop_types": [
        "Auto Lift",
        "Auto Lift",
        "Auto Lift"
    ],
    "printer_model": "Bambu Lab P3C",
    "farthest_point_timelapse": "1",
    "ams_nozzle_idx": [
        "0"
    ],
    "deretract_speed_extruder_change": [
        "30",
        "30",
        "30"
    ],
    "sync_auxiliary_fan_to_second_fan": "1",
    "adaptive_layer_height": "0",
    "avoid_crossing_wall_includes_support": "0",
    "bottom_color_penetration_layers": "3",
    "bottom_shell_layers": "5",
    "bottom_shell_thickness": "0",
    "bottom_surface_density": "100",
    "bottom_surface_pattern": "monotonic",
    "bridge_flow": "1",
    "bridge_no_support": "0",
    "bridge_speed": [
        "50",
        "50",
        "50"
    ],
    "brim_object_gap": "0.1",
    "brim_width": "5",
    "circle_compensation_manual_offset": "0",
    "default_acceleration": [
        "20000",
        "20000",
        "20000"
    ],
    "detect_floating_vertical_shell": "1",
    "detect_overhang_wall": "1",
    "detect_thin_wall": "0",
    "draft_shield": "disabled",
    "elefant_foot_compensation": "0.18",
    "embedding_wall_into_infill": "0",
    "enable_arc_fitting": "0",
    "enable_circle_compensation": "0",
    "enable_prime_tower": "1",
    "enable_support": "0",
    "enable_support_ironing": "0",
    "enable_tower_interface_features": "1",
    "enable_wrapping_detection": "0",
    "filename_format": "{input_filename_base}_{filament_type[0]}_{print_time}.gcode",
    "fill_multiline": "1",
    "fuzzy_skin": "none",
    "fuzzy_skin_first_layer": "0",
    "fuzzy_skin_mode": "displacement",
    "fuzzy_skin_noise_type": "classic",
    "fuzzy_skin_octaves": "4",
    "fuzzy_skin_persistence": "0.5",
    "fuzzy_skin_point_distance": "0.8",
    "fuzzy_skin_scale": "1.0",
    "fuzzy_skin_thickness": "0.3",
    "gap_infill_speed": [
        "250",
        "150",
        "150"
    ],
    "infill_combination": "0",
    "infill_direction": "45",
    "infill_instead_top_bottom_surfaces": "0",
    "infill_lock_depth": "1.0",
    "infill_rotate_step": "0",
    "infill_shift_step": "0.4",
    "infill_wall_overlap": "15%",
    "initial_layer_line_width": "0.5",
    "initial_layer_infill_line_width": "0.6",
    "initial_layer_print_height": "0.2",
    "initial_layer_speed": [
        "50",
        "50",
        "50"
    ],
    "initial_layer_travel_acceleration": [
        "6000",
        "6000",
        "6000"
    ],
    "inner_wall_line_width": "0.45",
    "inner_wall_speed": [
        "100",
        "100"
    ],
    "interface_shells": "0",
    "internal_bridge_support_thickness": "0.8",
    "internal_solid_infill_line_width": "0.42",
    "internal_solid_infill_speed": [
        "250",
        "600",
        "250"
    ],
    "ironing_flow": "23%",
    "ironing_inset": "0.25",
    "ironing_spacing": "0.19",
    "ironing_speed": "40",
    "ironing_type": "no ironing",
    "layer_height": "0.2",
    "layer_time_smoothing": "0",
    "layer_time_smoothing_threshold": "30",
    "line_width": "0.42",
    "locked_skeleton_infill_pattern": "zigzag",
    "locked_skin_infill_pattern": "crosszag",
    "max_bridge_length": "0",
    "max_travel_detour_distance": "0",
    "minimum_sparse_infill_area": "15",
    "monotonic_travel_into_wall": "45.0",
    "only_one_wall_top": "1",
    "outer_wall_line_width": "0.42",
    "outer_wall_speed": [
        "60",
        "60"
    ],
    "overhang_totally_speed": [
        "10",
        "10",
        "10"
    ],
    "override_filament_scarf_seam_setting": "0",
    "pre_start_fan_time": [
        "0"
    ],
    "prime_tower_acceleration": "20000",
    "prime_tower_brim_width": "3",
    "prime_tower_enable_framework": "0",
    "prime_tower_feedrate_factor": "1",
    "prime_tower_flat_ironing": "0",
    "prime_tower_ironing_speed": "10",
    "prime_tower_lift_height": "-1",
    "prime_tower_lift_speed": "90",
    "prime_tower_line_ironing": "0",
    "prime_tower_line_width": "0.8",
    "prime_tower_max_speed": "90",
    "prime_tower_ramming_line_width": "0",
    "prime_tower_side_scrape": "1",
    "prime_tower_side_scrape_face": "front_back",
    "prime_tower_side_scrape_length": "2",
    "prime_tower_side_scrape_height": "1.5",
    "prime_tower_side_scrape_speed": "1400",
    "prime_tower_side_scrape_wall_gap": "0.2",
    "prime_tower_side_scrape_point_spacing": "1",
    "prime_tower_side_scrape_along_length": "2",
    "prime_tower_tail_speed_factor": "50%",
    "prime_tower_tail_slowdown_volume": "3",
    "prime_tower_width": "34",
    "prime_tower_wipe_distance": "0",
    "prime_tower_wipe_speed": "0",
    "print_sequence": "by layer",
    "print_settings_id": "0.20mm Standard @BBL P3C",
    "raft_layers": "0",
    "reduce_crossing_wall": "0",
    "reduce_infill_retraction_mode": "Auto",
    "resolution": "0.012",
    "scarf_angle_threshold": "155",
    "seam_embedded_headroom": "10",
    "seam_placement_away_from_overhangs": "0",
    "seam_position": "aligned",
    "seam_slope_gap": "0",
    "seam_slope_min_length": "10",
    "seam_slope_start_height": "10%",
    "seam_slope_type": "none",
    "skeleton_infill_density": "15%",
    "skeleton_infill_line_width": "0.45",
    "skin_infill_density": "15%",
    "skin_infill_depth": "2.0",
    "skin_infill_line_width": "0.45",
    "skirt_distance": "2",
    "skirt_height": "1",
    "skirt_loops": "0",
    "skirt_per_object": "1",
    "smooth_coefficient": "4",
    "solid_infill_filament": "0",
    "sparse_infill_density": "20%",
    "sparse_infill_filament": "0",
    "sparse_infill_lattice_angle_1": "-45",
    "sparse_infill_lattice_angle_2": "45",
    "sparse_infill_line_width": "0.45",
    "sparse_infill_pattern": "gyroid",
    "sparse_infill_speed": [
        "350",
        "600",
        "350"
    ],
    "spiral_mode": "0",
    "standby_temperature_delta": "-5",
    "support_base_pattern": "default",
    "support_base_pattern_spacing": "2.5",
    "support_bottom_z_distance": "0.2",
    "support_expansion": "0",
    "support_filament": "0",
    "support_interface_bottom_layers": "2",
    "support_interface_filament": "0",
    "support_interface_loop_pattern": "0",
    "support_interface_pattern": "auto",
    "support_interface_spacing": "0.5",
    "support_interface_speed": [
        "80",
        "80",
        "80"
    ],
    "support_interface_top_layers": "2",
    "support_ironing_direction": "0",
    "support_ironing_flow": "10%",
    "support_ironing_inset": "0.0",
    "support_ironing_pattern": "zig-zag",
    "support_ironing_spacing": "0.15",
    "support_ironing_speed": "30",
    "support_line_width": "0.42",
    "support_object_xy_distance": "0.35",
    "support_on_build_plate_only": "0",
    "support_speed": [
        "150",
        "150",
        "150"
    ],
    "support_style": "default",
    "support_threshold_angle": "30",
    "support_top_z_distance": "0.2",
    "support_type": "tree(auto)",
    "symmetric_infill_y_axis": "0",
    "top_color_penetration_layers": "5",
    "top_shell_layers": "5",
    "top_shell_thickness": "1.0",
    "top_solid_infill_flow_ratio": [
        "1",
        "1",
        "1"
    ],
    "top_surface_density": "100",
    "top_surface_line_width": "0.42",
    "top_surface_pattern": "monotonicline",
    "top_surface_speed": [
        "200",
        "200",
        "200"
    ],
    "travel_acceleration": [
        "25000",
        "25000",
        "25000"
    ],
    "travel_short_distance_acceleration": [
        "250",
        "250",
        "250"
    ],
    "travel_speed": [
        "1400",
        "1400",
        "1400"
    ],
    "tree_support_branch_angle": "45",
    "tree_support_branch_diameter": "2",
    "tree_support_wall_count": "-1",
    "wall_filament": "0",
    "wall_generator": "arachne",
    "wall_infill_order": "inner wall/outer wall/infill",
    "wall_loops": "6",
    "wipe_tower_no_sparse_layers": "0",
    "xy_contour_compensation": "0",
    "xy_hole_compensation": "0",
    "z_direction_outwall_speed_continuous": "0",
    "enable_overhang_speed": [
        "1",
        "1",
        "1"
    ],
    "enable_height_slowdown": [
        "0",
        "0",
        "0"
    ],
    "slowdown_start_height": [
        "0",
        "0",
        "0"
    ],
    "slowdown_start_speed": [
        "1000",
        "1000",
        "1000"
    ],
    "slowdown_start_acc": [
        "100000",
        "100000",
        "100000"
    ],
    "slowdown_end_height": [
        "400",
        "400",
        "400"
    ],
    "slowdown_end_speed": [
        "1000",
        "1000",
        "1000"
    ],
    "slowdown_end_acc": [
        "100000",
        "100000",
        "100000"
    ],
    "initial_layer_acceleration": [
        "500",
        "500",
        "500"
    ],
    "initial_layer_infill_speed": [
        "105",
        "105",
        "105"
    ],
    "inner_wall_acceleration": [
        "12000",
        "12000",
        "12000"
    ],
    "outer_wall_acceleration": [
        "7000",
        "7000",
        "7000"
    ],
    "overhang_1_4_speed": [
        "0",
        "0",
        "0"
    ],
    "overhang_2_4_speed": [
        "50",
        "50",
        "50"
    ],
    "overhang_3_4_speed": [
        "30",
        "30",
        "30"
    ],
    "overhang_4_4_speed": [
        "10",
        "10",
        "10"
    ],
    "print_extruder_id": [
        "1",
        "1",
        "1"
    ],
    "print_extruder_variant": [
        "Direct Drive Standard",
        "Direct Drive High Flow",
        "Direct Drive TPU285"
    ],
    "small_perimeter_speed": [
        "50%",
        "50%",
        "50%"
    ],
    "small_perimeter_threshold": [
        "0",
        "0",
        "0"
    ],
    "sparse_infill_acceleration": [
        "100%",
        "100%",
        "100%"
    ],
    "top_surface_acceleration": [
        "2000",
        "2000",
        "2000"
    ],
    "travel_speed_z": [
        "0",
        "0",
        "0"
    ],
    "vertical_shell_speed": [
        "80%",
        "80%",
        "80%"
    ],
    "enable_mixed_color_sublayer": "1",
    "curr_bed_type": "Textured PEI Plate",
    "brim_type": "no_brim",
    "activate_air_filtration": [
        "0",
        "0"
    ],
    "additional_cooling_fan_speed": [
        "10",
        "10"
    ],
    "additional_fan_full_speed_layer": [
        "0",
        "0"
    ],
    "chamber_temperatures": [
        "0",
        "0"
    ],
    "circle_compensation_speed": [
        "200",
        "200"
    ],
    "close_additional_fan_first_x_layers": [
        "3",
        "3"
    ],
    "close_fan_the_first_x_layers": [
        "3",
        "3"
    ],
    "complete_print_exhaust_fan_speed": [
        "70",
        "70"
    ],
    "cool_plate_temp": [
        "0",
        "0"
    ],
    "cool_plate_temp_initial_layer": [
        "0",
        "0"
    ],
    "cooling_perimeter_transition_distance": [
        "10",
        "10"
    ],
    "cooling_slowdown_logic": [
        "uniform_cooling",
        "uniform_cooling"
    ],
    "counter_coef_1": [
        "0",
        "0"
    ],
    "counter_coef_2": [
        "0.008",
        "0.008"
    ],
    "counter_coef_3": [
        "-0.041",
        "-0.041"
    ],
    "counter_limit_max": [
        "0.033",
        "0.033"
    ],
    "counter_limit_min": [
        "-0.035",
        "-0.035"
    ],
    "diameter_limit": [
        "50",
        "50"
    ],
    "during_print_exhaust_fan_speed": [
        "70",
        "70"
    ],
    "eng_plate_temp": [
        "70",
        "70"
    ],
    "eng_plate_temp_initial_layer": [
        "70",
        "70"
    ],
    "fan_cooling_layer_time": [
        "30",
        "30"
    ],
    "fan_max_speed": [
        "60",
        "60"
    ],
    "fan_min_speed": [
        "20",
        "20"
    ],
    "filament_adaptive_volumetric_speed": [
        "0",
        "0",
        "0",
        "0"
    ],
    "filament_bridge_speed": [
        "25",
        "25",
        "25",
        "25"
    ],
    "filament_change_length": [
        "5",
        "5"
    ],
    "filament_change_length_nc": [
        "0",
        "0"
    ],
    "filament_contact_safe": "1",
    "filament_cooling_before_tower": [
        "0",
        "0",
        "0",
        "0"
    ],
    "filament_cost": [
        "13.99",
        "13.99"
    ],
    "filament_density": [
        "1.25",
        "1.25"
    ],
    "filament_deretraction_speed": [
        "nil",
        "nil",
        "nil",
        "nil"
    ],
    "filament_dev_ams_drying_ams_limitations": [
        "1",
        "0",
        "2",
        "3",
        "1",
        "0",
        "2",
        "3"
    ],
    "filament_dev_ams_drying_heat_distortion_temperature": [
        "75",
        "75",
        "70",
        "70",
        "75",
        "75",
        "70",
        "70"
    ],
    "filament_dev_ams_drying_temperature": [
        "65",
        "65",
        "55",
        "55",
        "65",
        "65",
        "65",
        "65",
        "65",
        "65",
        "55",
        "55",
        "65",
        "65",
        "65",
        "65"
    ],
    "filament_dev_ams_drying_time": [
        "12",
        "12",
        "12",
        "12",
        "12",
        "12",
        "12",
        "12",
        "12",
        "12",
        "12",
        "12",
        "12",
        "12",
        "12",
        "12"
    ],
    "filament_dev_chamber_drying_bed_temperature": [
        "80",
        "80"
    ],
    "filament_dev_chamber_drying_time": [
        "12.0",
        "12.0"
    ],
    "filament_dev_drying_cooling_temperature": [
        "55",
        "55"
    ],
    "filament_dev_drying_softening_temperature": [
        "60",
        "60",
        "75",
        "75",
        "60",
        "60",
        "75",
        "75"
    ],
    "filament_diameter": [
        "1.75",
        "1.75"
    ],
    "filament_emission_safe": "1",
    "filament_enable_overhang_speed": [
        "1",
        "1",
        "1",
        "1"
    ],
    "filament_extruder_compatibility": [
        "0",
        "0"
    ],
    "filament_extruder_variant": [
        "Direct Drive Standard",
        "Direct Drive High Flow",
        "Direct Drive Standard",
        "Direct Drive High Flow"
    ],
    "filament_flow_ratio": [
        "0.95",
        "0.95",
        "0.95",
        "0.95"
    ],
    "filament_flush_temp": [
        "0",
        "0",
        "0",
        "0"
    ],
    "filament_flush_temp_fast": [
        "0",
        "0",
        "0",
        "0"
    ],
    "filament_flush_volumetric_speed": [
        "0",
        "0",
        "0",
        "0"
    ],
    "filament_idle_travel_cooling_enabled": "0",
    "filament_ingredients_safe": "1",
    "filament_is_support": [
        "0",
        "0"
    ],
    "filament_long_retractions_when_cut": [
        "0",
        "0",
        "0",
        "0"
    ],
    "filament_long_retractions_when_ec": [
        "nil",
        "nil"
    ],
    "filament_max_volumetric_speed": [
        "18",
        "21",
        "18",
        "21"
    ],
    "filament_metal_stickiness": [
        "High",
        "High"
    ],
    "filament_minimal_purge_on_wipe_tower": [
        "15",
        "15"
    ],
    "filament_overhang_1_4_speed": [
        "0",
        "0",
        "0",
        "0"
    ],
    "filament_overhang_2_4_speed": [
        "50",
        "50",
        "50",
        "50"
    ],
    "filament_overhang_3_4_speed": [
        "30",
        "30",
        "30",
        "30"
    ],
    "filament_overhang_4_4_speed": [
        "10",
        "10",
        "10",
        "10"
    ],
    "filament_overhang_totally_speed": [
        "10",
        "10",
        "10",
        "10"
    ],
    "filament_pre_cooling_temperature": [
        "230",
        "230",
        "230",
        "230"
    ],
    "filament_pre_cooling_temperature_nc": [
        "0",
        "0",
        "0",
        "0"
    ],
    "filament_pre_heating_enabled": [
        "1",
        "1"
    ],
    "filament_preheat_temperature_delta": [
        "10",
        "10",
        "10",
        "10"
    ],
    "filament_prime_tower_speed_factor_curve": [
        "0.5,1",
        "0.5,1"
    ],
    "filament_prime_volume": [
        "30",
        "30"
    ],
    "filament_prime_volume_nc": [
        "60",
        "60"
    ],
    "filament_printable": [
        "3",
        "3"
    ],
    "filament_ramming_travel_time": [
        "0",
        "0",
        "0",
        "0"
    ],
    "filament_ramming_travel_time_nc": [
        "0",
        "0",
        "0",
        "0"
    ],
    "filament_ramming_volumetric_speed": [
        "-1",
        "-1",
        "-1",
        "-1"
    ],
    "filament_ramming_volumetric_speed_nc": [
        "-1",
        "-1",
        "-1",
        "-1"
    ],
    "filament_retract_before_wipe": [
        "nil",
        "nil",
        "nil",
        "nil"
    ],
    "filament_retract_length_nc": [
        "14",
        "14",
        "14",
        "14"
    ],
    "filament_retract_restart_extra": [
        "nil",
        "nil",
        "nil",
        "nil"
    ],
    "filament_retract_when_changing_layer": [
        "nil",
        "nil",
        "nil",
        "nil"
    ],
    "filament_retraction_distances_when_cut": [
        "10",
        "10",
        "10",
        "10"
    ],
    "filament_retraction_distances_when_ec": [
        "nil",
        "nil"
    ],
    "filament_retraction_length": [
        "0.4",
        "0.4",
        "0.4",
        "0.4"
    ],
    "filament_retraction_minimum_travel": [
        "nil",
        "nil",
        "nil",
        "nil"
    ],
    "filament_retraction_speed": [
        "nil",
        "nil",
        "nil",
        "nil"
    ],
    "filament_scarf_gap": [
        "0%",
        "0%"
    ],
    "filament_scarf_height": [
        "10%",
        "10%"
    ],
    "filament_scarf_length": [
        "10",
        "10"
    ],
    "filament_scarf_seam_type": [
        "none",
        "none"
    ],
    "filament_settings_id": [
        "Bambu PETG Basic @BBL P3C",
        "Bambu PETG Basic @BBL P3C"
    ],
    "filament_shrink": [
        "100%",
        "100%"
    ],
    "filament_soluble": [
        "0",
        "0"
    ],
    "filament_tower_interface_pre_extrusion_dist": [
        "10",
        "10"
    ],
    "filament_tower_interface_pre_extrusion_length": [
        "0",
        "0"
    ],
    "filament_tower_interface_print_temp": [
        "-1",
        "-1"
    ],
    "filament_tower_interface_purge_volume": [
        "20",
        "20"
    ],
    "filament_tower_ironing_area": [
        "4",
        "4"
    ],
    "filament_type": [
        "PETG",
        "PETG"
    ],
    "filament_velocity_adaptation_factor": [
        "1",
        "1"
    ],
    "filament_vendor": [
        "Bambu Lab",
        "Bambu Lab"
    ],
    "filament_wipe": [
        "1",
        "1",
        "1",
        "1"
    ],
    "filament_wipe_distance": [
        "2",
        "2",
        "2",
        "2"
    ],
    "filament_z_hop": [
        "nil",
        "nil",
        "nil",
        "nil"
    ],
    "filament_z_hop_types": [
        "Spiral Lift",
        "Spiral Lift",
        "Spiral Lift",
        "Spiral Lift"
    ],
    "first_x_layer_fan_speed": [
        "0",
        "0"
    ],
    "full_fan_speed_layer": [
        "0",
        "0"
    ],
    "hole_coef_1": [
        "0",
        "0"
    ],
    "hole_coef_2": [
        "-0.008",
        "-0.008"
    ],
    "hole_coef_3": [
        "0.23415",
        "0.23415"
    ],
    "hole_limit_max": [
        "0.22",
        "0.22"
    ],
    "hole_limit_min": [
        "0.088",
        "0.088"
    ],
    "hot_plate_temp": [
        "70",
        "70"
    ],
    "hot_plate_temp_initial_layer": [
        "70",
        "70"
    ],
    "effect_plate_temp": [
        "70",
        "70"
    ],
    "effect_plate_temp_initial_layer": [
        "70",
        "70"
    ],
    "impact_strength_z": [
        "13.6",
        "13.6"
    ],
    "long_retractions_when_ec": [
        "0",
        "0",
        "0",
        "0"
    ],
    "no_slow_down_for_cooling_on_outwalls": [
        "0",
        "0"
    ],
    "nozzle_temperature": [
        "255",
        "255",
        "255",
        "255"
    ],
    "nozzle_temperature_initial_layer": [
        "245",
        "245",
        "245",
        "245"
    ],
    "nozzle_temperature_range_high": [
        "270",
        "270"
    ],
    "nozzle_temperature_range_low": [
        "230",
        "230"
    ],
    "overhang_fan_speed": [
        "90",
        "90"
    ],
    "overhang_fan_threshold": [
        "10%",
        "10%"
    ],
    "override_process_overhang_speed": [
        "0",
        "0",
        "0",
        "0"
    ],
    "reduce_fan_stop_start_freq": [
        "1",
        "1"
    ],
    "required_nozzle_HRC": [
        "3",
        "3"
    ],
    "retraction_distances_when_ec": [
        "10",
        "10",
        "10",
        "10"
    ],
    "slow_down_for_layer_cooling": [
        "1",
        "1"
    ],
    "slow_down_layer_time": [
        "12",
        "12"
    ],
    "slow_down_min_speed": [
        "10",
        "10",
        "10",
        "10"
    ],
    "supertack_plate_temp": [
        "60",
        "60"
    ],
    "supertack_plate_temp_initial_layer": [
        "60",
        "60"
    ],
    "temperature_vitrification": [
        "55",
        "55"
    ],
    "textured_plate_temp": [
        "70",
        "70"
    ],
    "textured_plate_temp_initial_layer": [
        "70",
        "70"
    ],
    "volumetric_speed_coefficients": [
        "0 0 0 0 0 0",
        "0 0 0 0 0 0",
        "0 0 0 0 0 0",
        "0 0 0 0 0 0"
    ],
    "filament_adhesiveness_category": [
        "300",
        "300"
    ],
    "fins_extrude_safe_temp": [
        "71",
        "71"
    ],
    "filament_retract_length_toolchange": [
        "nil",
        "nil",
        "nil",
        "nil"
    ],
    "filament_retract_restart_extra_toolchange": [
        "nil",
        "nil",
        "nil",
        "nil"
    ],
    "min_temperature_when_ec": [
        "80",
        "80"
    ],
    "filament_colour": [
        "#141414",
        "#FFFFFF"
    ],
    "filament_self_index": [
        "1",
        "1",
        "2",
        "2"
    ],
    "filament_ids": [
        "GFG00",
        "GFG00"
    ],
    "filament_map": [
        "1",
        "1"
    ],
    "filament_map_mode": "Auto For Flush",
    "wipe_tower_x": [
        "9"
    ],
    "wipe_tower_y": [
        "214"
    ],
    "flush_volumes_matrix": [
        "0",
        "650",
        "300",
        "0"
    ],
    "flush_volumes_vector": [
        "140",
        "140",
        "140",
        "140"
    ],
    "flush_multiplier": "1",
    "flush_into_infill": "0",
    "flush_into_support": "0",
    "flush_into_objects": "0",
    "different_settings_to_system": [
        "",
        "",
        "",
        ""
    ],
    "inherits_group": [
        "",
        "",
        "",
        ""
    ]
}
export_dishes(Path(bpy.path.abspath('//')) / ('双色导出-' + datetime.datetime.now().strftime('%Y%m%d-%H%M%S')), json.dumps(profile).encode())
