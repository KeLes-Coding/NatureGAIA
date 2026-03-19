import os
from openai import OpenAI

# 直接使用您提供的 API Key
# 警告：在生产环境中不建议直接将密钥写入代码。
# DS
# api_key = "sk-138facbf354a48e1a0bff70c4ac8a06a"
api_key = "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"

client = OpenAI(
    api_key=api_key,
    base_url="https://openrouter.ai/api/v1",
)

try:
    completion = client.chat.completions.create(
        model="qwen/qwen2.5-vl-32b-instruct",  # 已将模型更换为 qwen-vl-plus，通常 VL 系列模型支持图像识别
        messages=[
            {
                "role": "system",
                "content": [{"type": "text", "text": "You are a helpful assistant."}],
            },
            {
                "role": "user",
                "content": [
                    # {
                    #     "type": "image_url",
                    #     "image_url": {
                    #         "url": "https://help-static-aliyun-doc.aliyuncs.com/file-manage-files/zh-CN/20241108/ctdzex/biaozhun.jpg"
                    #     },
                    # },
                    {
                        "type": "text",
                        "text": "Hello! How are you? 你能告诉我 123 * 456 等于多少吗？",
                    },
                ],
            },
        ],
        # --- 新增参数以测试 logprobs ---
        logprobs=True,
        # top_logprobs=5,  # 获取每个位置概率最高的 5 个 token
        temperature=1.9,
    )

    # 打印原始的文本输出
    print("模型输出的文本内容:")
    print(completion)
    print(completion.choices[0].message.content)
    print("\n" + "=" * 30 + "\n")  # 分隔符

    # 检查并打印 logprobs 信息
    if completion.choices[0].logprobs:
        print("Logprobs 信息获取成功！")
        # 遍历每个 token 的 logprobs 信息
        for logprob_info in completion.choices[0].logprobs.content:
            token_str = logprob_info.token
            logprob_val = logprob_info.logprob
            print(f"Token: '{token_str}', Logprob: {logprob_val:.4f}")

            # 打印该位置 top_logprobs 的详细信息
            if logprob_info.top_logprobs:
                print("  Top Logprobs:")
                for top_logprob in logprob_info.top_logprobs:
                    top_token = top_logprob.token
                    top_logprob_val = top_logprob.logprob
                    print(f"    - Token: '{top_token}', Logprob: {top_logprob_val:.4f}")
    else:
        print("模型返回结果中不包含 Logprobs 信息。")

except Exception as e:
    print(f"调用 API 时发生错误: {e}")
