# STL всех печатных деталей (и оранжевых вставок) в координатах модели
import FreeCAD as App, Part, MeshPart, json, os, sys, re
D=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); out=D+"/.work/print/raw"; os.makedirs(out,exist_ok=True)
d=App.openDocument(D+"/ETZ_Robot.FCStd")
P=["Body003","Body_Cap","Body_Pulley2","Body_Elbow","Body_ElbowCap","Body_Elbow2","Body_Elbow2Cap","Body_RodJoint","Body_RodJointCap","Body_Rod","FR_Column","FR_Pult","EF_Bracket","EF_BracketCap","CR_Carriage","CR_CupHolder","CAM_Head","CAM_Hub","CAM_HubCap","CAM_Bracket","EL_HallBr1","EL_HallBr2","DK_MotorCap",
"EF_GearZ","CR_GearSp","CR_GearRt","CAM_GearSv","PW_SpOut","Body_Prost","PR_Up","FR_ShaftBushLo","FR_ShaftBushHi","PV_SpIn","CR_InnerSp","CR_Ext","CAM_SpIn","CAM_SpTop","CAM_CenLo","CAM_CenHi"]
P+=[o.Name for o in d.Objects if o.Name.startswith("RD_") and "тулк" in o.Label]
P+=[o.Name for o in d.Objects if o.Name.startswith("DK_") and o.Name!="DK_MotorCap"]
info={}
for n in P:
    o=d.getObject(n)
    if o is None: print("НЕТ",n); continue
    s=o.Shape.copy(); s.Placement=o.getGlobalPlacement()*o.Placement.inverse()*s.Placement
    m=MeshPart.meshFromShape(Shape=s,LinearDeflection=0.015,AngularDeflection=0.15,Relative=False)
    m.write("%s/%s.stl"%(out,n)); info[n]=dict(l=o.Label,v=s.Volume,solids=len(s.Solids),ok=s.isValid(),facets=m.CountFacets,solidmesh=m.isSolid())
# плоские детали из фанеры — контур в DXF
json.dump(info,open(out+"/info.json","w"),ensure_ascii=False,indent=0)
for k,v in info.items(): print("RAW",k,v)
sys.stdout.flush(); os._exit(0)
