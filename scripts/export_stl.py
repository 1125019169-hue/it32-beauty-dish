# SPDX-License-Identifier: MIT
# Copyright (c) 2026 1125019169-hue
# 选中本脚本后在文本编辑器按 Alt+P（Mac 为 Option+P）。
# 仅导出本文件的 iT32 零件，保留打印朝向。无需选择对象、应用修改器或开启自动执行。
import bpy,struct,datetime
from pathlib import Path
import numpy as np
def export_print_set():
 bpy.context.view_layer.update()
 graph=bpy.context.evaluated_depsgraph_get()
 root=Path(bpy.path.abspath('//'))/('重新导出-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
 results=[]
 for o in bpy.context.scene.objects:
  if o.get('ID','') not in (['feeler','socket','coupon','ring','Adish','Bdish']+[s+'star'+str(k) for s in 'AB' for k in range(3,7)]):continue
  if o.hide_viewport or not o.get('stl'):continue
  me=o.evaluated_get(graph).data;me.calc_loop_triangles()
  p=np.empty(len(me.vertices)*3,np.float32);me.vertices.foreach_get('co',p)
  f=np.empty(len(me.loop_triangles)*3,np.int32);me.loop_triangles.foreach_get('vertices',f)
  tr=p.reshape(-1,3)[f].reshape(-1,3,3)
  if o.get('flip'):tr*=np.array([1,-1,-1],np.float32)
  tr[:,:,2]-=tr[:,:,2].min()
  n=np.cross(tr[:,1]-tr[:,0],tr[:,2]-tr[:,0]);l=np.linalg.norm(n,axis=1)
  if min(l)<1e-7:raise RuntimeError('零件有退化面，请检查参数 '+o.name)
  buf=np.zeros(len(tr),dtype=[('n','<f4',(3,)),('v','<f4',(3,3)),('a','<u2')])
  buf['n']=n/l[:,None];buf['v']=tr
  results.append((o['stl'],bytes(80)+struct.pack('<I',len(buf))+buf.tobytes()))
 if len(set(x[0] for x in results))!=8 or len(results)!=8:raise RuntimeError('应有八件。检查两组支撑杆数量、隐藏状态与集合开关。')
 root.mkdir(exist_ok=False)
 for file,data in results:
  path=root/file;path.parent.mkdir(exist_ok=True);path.write_bytes(data)
 print(root)
 if not bpy.app.background:
  def draw(self,context):self.layout.label(text='已导出 8 件，位于工程同目录的 '+root.name)
  bpy.context.window_manager.popup_menu(draw,title='iT32   |   STL 导出完成',icon='CHECKMARK')
export_print_set()
