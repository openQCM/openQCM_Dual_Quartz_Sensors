"""Render the TWIN case from the production STEP files (converted to STL). Usage: render_case.py stl_dir out_dir"""
import vtk,json,sys
D,O=sys.argv[1:3]
def act(f,c,M=None,spec=.12):
    r=vtk.vtkSTLReader();r.SetFileName(f"{D}/{f}");src=r
    if M:
        t=vtk.vtkTransform();t.SetMatrix(M);tf=vtk.vtkTransformPolyDataFilter();tf.SetTransform(t);tf.SetInputConnection(r.GetOutputPort());src=tf
    n=vtk.vtkPolyDataNormals();n.SetInputConnection(src.GetOutputPort());n.SetFeatureAngle(28);n.SplittingOn();n.ConsistencyOn()
    m=vtk.vtkPolyDataMapper();m.SetInputConnection(n.GetOutputPort());m.ScalarVisibilityOff();a=vtk.vtkActor();a.SetMapper(m)
    p=a.GetProperty();p.SetColor(*c);p.SetAmbient(.22);p.SetDiffuse(.8);p.SetSpecular(spec);p.SetSpecularPower(18);return a
B=[0,0,1,0, 0,1,0,0, -1,0,0,.8, 0,0,0,1]   # CASE-BOTTOM -> board axes (x right, y connectors, z up)
PTS={"refout":(11.5,27.7,.3),"refin":(3.8,27.7,.3),"sensout":(-3.8,27.7,.3),"sensin":(-11.5,27.7,.3),"fan":(22.3,26,5),"temp":(-22.3,26,5),"usb":(17.4,-29,12.3),"jack":(16.9,-31,2.5),"ttl":(0,-31,.3)}
VIEWS={"case_conn":((35,190,150),(0,2,3)),"case_rear":((45,-215,105),(0,-14,3)),"case_hero":((-105,170,150),(0,-10,3))}
res={}
for name,(pos,foc) in VIEWS.items():
    w=vtk.vtkRenderWindow();w.SetOffScreenRendering(1);w.SetSize(2400,1700);w.SetMultiSamples(8)
    R=vtk.vtkRenderer();R.SetBackground(1,1,1);w.AddRenderer(R)
    for a in(act("bottom.stl",(.80,.82,.84),B),act("back.stl",(.80,.82,.84)),act("board.stl",(.16,.17,.18),None,.4)):R.AddActor(a)
    for p,i in(((1,1.2,2.2),.62),((-1.6,.4,1),.3),((.3,-1.6,1.2),.38)):
        l=vtk.vtkLight();l.SetLightTypeToSceneLight();l.SetPositional(0);l.SetPosition(*[q*100 for q in p]);l.SetFocalPoint(0,0,0);l.SetIntensity(i);R.AddLight(l)
    c=R.GetActiveCamera();c.SetPosition(*pos);c.SetFocalPoint(*foc);c.SetViewUp(0,0,1);c.SetViewAngle(24);R.ResetCameraClippingRange()
    b=vtk.vtkRenderStepsPass();s=vtk.vtkSSAOPass();s.SetRadius(8);s.SetBias(.1);s.SetKernelSize(160);s.BlurOn();s.SetDelegatePass(b);R.SetPass(s)
    w.Render();res[name]={}
    for k,p in PTS.items():
        R.SetWorldPoint(*p,1);R.WorldToDisplay();x,y,_=R.GetDisplayPoint();res[name][k]=(round(x),round(1700-y))
    g=vtk.vtkWindowToImageFilter();g.SetInput(w);g.ReadFrontBufferOff();q=vtk.vtkPNGWriter();q.SetFileName(f"{O}/{name}.png");q.SetInputConnection(g.GetOutputPort());q.Write()
json.dump(res,open(f"{O}/case_points.json","w"));print(res)
