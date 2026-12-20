"""Q1 播报。常驻模式复用 ROS 客户端，每条台词只请求一次。"""
import sys
import time
import uuid

SERVICE='/aimdk_5Fmsgs/srv/PlayTts'

class Speaker:
    def __init__(self):
        import rclpy
        from rclpy.signals import SignalHandlerOptions
        from aimdk_msgs.srv import PlayTts
        from aimdk_msgs.msg import TtsPriorityLevel
        self.ros=rclpy
        self.request=PlayTts.Request
        self.priority=int(TtsPriorityLevel.INTERACTION_L6)
        rclpy.init(args=[],signal_handler_options=SignalHandlerOptions.NO)
        self.node=rclpy.create_node('mmq_voice_'+uuid.uuid4().hex[:8])
        self.client=self.node.create_client(PlayTts,SERVICE)
        self.since=time.monotonic()
        self.pending=None

    def ready(self):
        # Service graph listings can include our own client without a server.
        return self.client.service_is_ready()

    def send(self,text):
        if not text or len(text)>100 or not self.ready():
            raise RuntimeError('播报服务不可用')
        if self.pending and not self.pending.done():
            self.client.remove_pending_request(self.pending)
        q=self.request()
        q.header.header.stamp=self.node.get_clock().now().to_msg()
        q.tts_req.text=text
        q.tts_req.trace_id='mmq_'+uuid.uuid4().hex[:12]
        q.tts_req.domain='bear_interaction'
        q.tts_req.priority_level.value=self.priority
        q.tts_req.is_interrupted=False
        self.pending=self.client.call_async(q)
        return self.pending

    def close(self):
        self.node.destroy_node()
        self.ros.shutdown()


def say(text):
    voice=Speaker()
    try:
        for _ in range(60):
            if voice.ready():
                break
            time.sleep(.2)
        f=voice.send(text)
        print('已发出一次播报请求，等待主控回执。')
        voice.ros.spin_until_future_complete(voice.node,f,timeout_sec=6)
        if not f.done():
            print('未收到回执，可能已经播出。不会自动重发。')
            return 2
        if not f.result().tts_resp.is_success:
            print('主控未接受播报')
            return 1
        print('主控已接收播报请求')
        return 0
    finally:
        voice.close()


if __name__=='__main__':
    sys.exit(say(sys.stdin.readline().strip()))
