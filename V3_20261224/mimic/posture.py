"""Read-only Q1 preview. No command publishers or mode changes."""
import math
import time


def posture_status(mode, expected, sample, rest):
    if mode is None or sample is None or len(sample) != len(rest):
        return 'feedback'
    if mode != (expected, 100):
        return 'mode'
    if not all(math.isfinite(v) for v in sample):
        return 'feedback'
    if any(abs(v - r) > .105 for v, r in zip(sample, rest)):
        return 'rest'
    return 'ready'


def preview_gate():
    import os, select, sys, rclpy, upper
    from rclpy.qos import qos_profile_sensor_data
    from rclpy.signals import SignalHandlerOptions
    from aimdk_msgs.srv import GetMcAction
    from sensor_msgs.msg import JointState

    rclpy.init(args=[], signal_handler_options=SignalHandlerOptions.NO)
    node = rclpy.create_node('mmq_preview_' + str(os.getpid()))
    stamp, pose = 0., None

    def update(msg):
        nonlocal stamp, pose
        state = dict(zip(msg.name, msg.position))
        pose = tuple(state.get(k, math.nan) for k in upper.NAMES)
        stamp = time.monotonic()

    try:
        node.create_subscription(JointState, '/upper_body_joint_states', update, qos_profile_sensor_data)
        client = node.create_client(GetMcAction, '/aimdk_5Fmsgs/srv/GetMcAction')
        check_at = pending_at = 0.
        pending = previous = None
        # stdin EOF closes this read-only node when the SSH owner goes away.
        while rclpy.ok():
            if select.select([sys.stdin], [], [], 0)[0]:
                return True
            rclpy.spin_once(node, timeout_sec=.025)
            now = time.monotonic()
            if pending is None:
                if now < check_at:
                    continue
                check_at = now + .45
                if client.service_is_ready():
                    req = GetMcAction.Request()
                    req.request.header.stamp = node.get_clock().now().to_msg()
                    pending = client.call_async(req)
                    pending_at = now
                    continue
                mode = None
            elif pending.done():
                response = pending.result()
                mode = (response.info.action_desc, response.info.status.value) if response.header.code == 0 else None
                pending = None
            elif now - pending_at > 1.25:
                pending.cancel()
                pending = mode = None
            else:
                continue
            status = posture_status(mode, upper.WALK, pose if now - stamp < .25 else None, upper.REST)
            if status == 'ready':
                if previous is None or max(abs(a-b) for a,b in zip(previous, pose)) > .035:
                    status = 'settling'
                previous = pose
            else:
                previous = None
            print('SDK_' + status.upper(), flush=True)
        return False
    finally:
        node.destroy_node()
        rclpy.try_shutdown()
