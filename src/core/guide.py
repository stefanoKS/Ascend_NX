"""Synthetic design with a shared pin, drilled plate and opposite-hand stops."""

from math import pi
from assembly.actions import add_component,constrain,mirror,regroup,fix
from .design import feature
from .frames import ABS,Frame
from .model import Document
from .organize import group,rename,modify


def guide(full=True):
    d=Document()
    try:
        commit=d.commit
        commit(rename(d,"","Guide"))
        d.parameter("HalfSpacing","length","35 mm")
        d.parameter("HeadHeight","length","4 mm")
        plate=commit(add_component(d,"Plate-1",new_name="Plate",fixed=True))
        d.make_work_part(plate)
        a=d.add("csys","Plate CSYS")
        top=d.add("plane","Plate top",mode="offset",plane=a+".XY",distance=10)
        sketch=feature("sketch","Plate footprint",dict(plane=a+".XY",horizontal=a+".X",
                   elements=[dict(type="rectangle",x=-60,y=-30,width=120,height=64)]))
        blank=commit(d.plan_feature("extrude","Plate blank",dict(section=sketch["id"],end=10),nested=sketch))
        line=d.create("sketch","Trim line",plane=a+".XY",
                      elements=[dict(type="line",x=-62,y=30,x2=62,y2=30)])
        sheet=d.create("extrude","Back limit",section=line,start=-2,end=12,output="Sheet")
        commit(modify(d,sheet,construction=True,hidden=True))
        trim=d.create("trim","Square back",target=blank,tool=sheet,keep="Origin")
        hole=d.create("hole","Left bore",target=trim,plane=trim+".Top",x="-HalfSpacing",y=0,diameter=10)
        pair=d.create("mirror","Right bore",target=hole,base=trim,plane=a+".YZ")
        commit(modify(d,pair,color=[.31,.57,.72]))
        commit(group(d,"Stock and trim",[sketch["id"],blank,line,sheet,trim]))
        commit(group(d,"Locating holes",[hole,pair]))
        d.make_work_part("")
        pin=commit(add_component(d,"Pin-L",new_name="Pin",frame=Frame((-28,6,18))))
        d.make_work_part(pin)
        profile=d.create("sketch","Spindle section",plane="ABS.ZX",elements=[
            dict(type="polyline",points=[[-10,0],[-10,5],[0,5],[0,8],["HeadHeight",8],
                                         ["HeadHeight",0]],closed=True)])
        turning=d.create("revolve","Pin head and shaft",axis="ABS.Z",section=profile)
        commit(modify(d,turning,color=[.85,.64,.28]))
        d.make_work_part("")
        axis=commit(constrain(d,"Coaxial",pin,plate,"ABS.Z",hole+".Axis",name="Left axis"))
        seat=commit(constrain(d,"Touch",pin,plate,"ABS.XY",top,name="Shoulder contact"))
        commit(mirror(d,pin,"ABS.YZ","Pin-R",mapping={axis:pair+".Axis",seat:top}))
        if full:
            left=commit(add_component(d,"Left",new_name="StopL",frame=Frame((-52,12,10)),fixed=True))
            d.make_work_part(left)
            stock=d.create("block","Stop blank",x=0,y=0,z=0,length=24,width=16,height=8)
            bore=d.create("hole","Blind bore",target=stock,x=5,y=4,diameter=4,through=False,depth=3)
            commit(modify(d,bore,color=[.33,.67,.55]))
            d.make_work_part("")
            right=commit(mirror(d,left,"ABS.YZ","StopR","Linked hand"))
            commit(rename(d,right,"Right"))
            commit(fix(d,right))
            parent=commit(regroup(d,[left,right],"Stops",ABS.offset((0,12,10),(0,0,pi/2))))
            commit(rename(d,parent,"Stops-1"))
            commit(fix(d,parent))
        d.host.clearUndos()
        d.saved=d.state()
        return d
    except Exception:
        d.close()
        raise
