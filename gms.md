# GMS 요청 예시

아래 예시를 실행하기 전에 서버 환경변수 `GMS_KEY`를 설정하세요.

## 텍스트 생성

```sh
curl "https://gms.ssafy.io/gmsapi/api.openai.com/v1/chat/completions" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $GMS_KEY" \
  -d '{
    "model": "gpt-5-nano",
    "messages": [
      {
        "role": "developer",
        "content": "한국어로 답변하세요"
      },
      {
        "role": "user",
        "content": "2024년 전체 생산 데이터를 요약해 주세요."
      }
    ]
  }'
```

## 이미지 생성

```sh
curl "https://gms.ssafy.io/gmsapi/generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash-exp-image-generation:generateContent" \
  -H "Content-Type: application/json" \
  -H "x-goog-api-key: $GMS_KEY" \
  -X POST \
  -d '{
    "contents": [
      {
        "parts": [
          {
            "text": "학생 커리어 대시보드를 위한 깔끔한 3D 앱 일러스트를 만들어 주세요."
          }
        ]
      }
    ],
    "generationConfig": {
      "responseModalities": ["Text", "Image"]
    }
  }'
```
