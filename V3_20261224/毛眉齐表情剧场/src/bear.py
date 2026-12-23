LIMITS = dict(F=[50,140,100], W=[50,140,100], G=[30,170,100], S=[30,170,100],
              A=[30,140,90], U=[60,170,120], M=[40,160,160],
              E=[50,110,110], X=[50,110,50], D=[60,95,75], P=[50,130,90],
              I=[80,115,None], K=[70,105,None])
HOME = {k:x[2] for k,x in LIMITS.items() if x[2] is not None}
# LIMITS must match the existing X5 calibration for the connection handshake.
# The theatre uses opening angle. Camera checks show the linkage is reversed.
HOME['M']=40
def board_targets(pose):
    return {k:200-v if k=='M' else v for k,v in pose.items()}

BOUNDS = dict(F=(68,132), W=(68,132), G=(46,154), S=(46,154),
              A=(44,119), U=(89,160), M=(40,160), E=(60,110),
              X=(50,100), D=(67,84), P=(73,107))

def check(targets):
    if not isinstance(targets,dict):
        raise ValueError('无效目标')
    for c,v in targets.items():
        if c not in BOUNDS or type(v) is not int or not BOUNDS[c][0] <= v <= BOUNDS[c][1]:
            raise ValueError('通道或幅度不允许 '+str(c))

def check_smile(pose):
    if pose.get('M',40)>40 and not (pose.get('A',90)<90 and pose.get('U',120)>120):
        raise ValueError('张嘴时两侧嘴角必须上扬')

def compile_scene(scene, strength=100):
    """预先校验完整序列，展开继承值。空字典表示回到本段用过的通道的自然位。"""
    if type(strength) is not int or strength not in (75,100):
        raise ValueError('幅度必须为 75 或 100')
    frames = scene['frames']
    if not 2 <= len(frames) <= (36 if scene.get('id')=='ma_call' else 16) or frames[-1]['targets'] != {}:
        raise ValueError('动作应以归位结束')
    pose, used, plan = HOME.copy(),set(),[]
    for f in frames:
        ms,hold,t=f['ms'],f['hold'],f['targets']
        check(t)
        if (type(ms) is not int or not 350<=ms<=2500 or
            type(hold) is not int or not 0<=hold<=1800):
            raise ValueError('过渡或停留时间无效')
        new=pose.copy() if t else HOME.copy()
        for c,v in t.items():
            delta=(v-HOME[c])*strength
            new[c]=HOME[c]+(1 if delta>=0 else -1)*((abs(delta)+50)//100)
        check_smile(new)
        send={c:v for c,v in new.items() if pose[c]!=v}
        for c,v in send.items():
            if abs(v-pose[c])*1000 > (12 if c in 'DP' else 55)*ms:
                raise ValueError('目标变化过快 '+c)
        used.update(send)
        plan.append((send,ms,hold))
        pose=new
    if not used or sum(t+h for _,t,h in plan)>(30000 if scene.get('id')=='ma_call' else 18000 if scene.get('id')=='kx_hero' else 12000):
        raise ValueError('动作为空或过长')
    return {c:v for c,v in HOME.items() if c in used},plan
