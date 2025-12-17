
from config import QWEN_API_KEY
import pyaudio
import dashscope
from dashscope.audio.tts_v2 import *
from http import HTTPStatus
from dashscope import Generation

# 若没有将API Key配置到环境变量中，需将下面这行代码注释放开，并将apiKey替换为自己的API Key
dashscope.api_key = QWEN_API_KEY
model = "cosyvoice-v2"
voice = "longxiaochun_v2"


class Callback(ResultCallback):
    _player = None
    _stream = None

    def on_open(self):
        print("正在生成语音")
        self._player = pyaudio.PyAudio()
        self._stream = self._player.open(
            format=pyaudio.paInt16, channels=1, rate=22050, output=True
        )

    def on_complete(self):
        pass
        # print("speech synthesis task complete successfully.")

    def on_error(self, message: str):
        pass
        # print(f"speech synthesis task failed, {message}")

    def on_close(self):
        # print("websocket is closed.")
        # stop player
        self._stream.stop_stream()
        self._stream.close()
        self._player.terminate()

    def on_event(self, message):
        pass
        # print(f"recv speech synthsis message {message}")

    def on_data(self, data: bytes) -> None:
        # print("audio result length:", len(data))
        self._stream.write(data)


def synthesizer_with_llm(text):
    callback = Callback()
    synthesizer = SpeechSynthesizer(
        model=model,
        voice=voice,
        format=AudioFormat.PCM_22050HZ_MONO_16BIT,
        callback=callback,
    )

    messages = [
        {"role": "system", "content": """
            你是一个实时的AI语音助手，用户会发送给你一段文本，
            你需要将其提取为可供朗读的文本并合成语音
            【要求】
            1.文本中的类似于json,python字典形式的文本，去除掉
            2.文本中的类似于markdown文档标签例如##，**，``等，还有其他的不可读出来的特殊符号，去除掉
            【注意】
            1.只合成用户输入的内容的语音！不要合成其他任何内容的语音!
            2.不要在加入类似于'以下是可朗读的文本'的前缀语音内容!
            """},
        {"role": "user", "content": str(text)}
    ]
    responses = Generation.call(
        model="qwen-turbo",
        messages=messages,
        result_format="message",  # set result format as 'message'
        stream=True,  # enable stream output
        incremental_output=True,  # enable incremental output
    )
    for response in responses:
        if response.status_code == HTTPStatus.OK:
            # print(response.output.choices[0]["message"]["content"], end="")
            synthesizer.streaming_call(response.output.choices[0]["message"]["content"])
        else:
            pass
            # print(
            #     "Request id: %s, Status code: %s, error code: %s, error message: %s"
            #     % (
            #         response.request_id,
            #         response.status_code,
            #         response.code,
            #         response.message,
            #     )
            # )
    synthesizer.streaming_complete()
    # print('requestId: ', synthesizer.get_last_request_id())


if __name__ == "__main__":
    synthesizer_with_llm(
        """
        今天是2023年5月1日，星期五，北京时间是2023-05-01 09:00:00"""
    )