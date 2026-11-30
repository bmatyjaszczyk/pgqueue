from pgqueue.registry import register


def send_email(payload):
    return "ok"


register("send_email", send_email)
