import { Button, Card, Empty, Input, List, Modal, Space, Statistic, Tag, Typography, message as antdMessage } from "antd";
import dayjs from "dayjs";
import { ImagePlus, Mic, Play, Square, Volume2 } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { client } from "../api/client";
import type { SpeakingQuestion, SpeakingSession } from "../types";

type SpeakingPhase = "idle" | "prep" | "recording" | "review";

export function SpeakingTraining() {
  const [question, setQuestion] = useState<SpeakingQuestion>();
  const [speakingSessions, setSpeakingSessions] = useState<SpeakingSession[]>([]);
  const [importOpen, setImportOpen] = useState(false);
  const [sourceTitle, setSourceTitle] = useState("近期雅思口语题库");
  const [questionBankText, setQuestionBankText] = useState("");
  const [speakingPhase, setSpeakingPhase] = useState<SpeakingPhase>("idle");
  const [prepSeconds, setPrepSeconds] = useState(60);
  const [recordSeconds, setRecordSeconds] = useState(120);
  const [transcript, setTranscript] = useState("");
  const [audioBlob, setAudioBlob] = useState<Blob>();
  const [audioUrl, setAudioUrl] = useState("");
  const [latestFeedback, setLatestFeedback] = useState("");
  const [loading, setLoading] = useState(false);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);

  const loadSpeakingSessions = () => client.getSpeakingSessions().then(setSpeakingSessions);

  useEffect(() => {
    loadSpeakingSessions();
  }, []);

  useEffect(() => {
    if (speakingPhase === "prep" && prepSeconds > 0) {
      const timer = window.setTimeout(() => setPrepSeconds((current) => current - 1), 1000);
      return () => window.clearTimeout(timer);
    }
    if (speakingPhase === "prep" && prepSeconds === 0) {
      startRecording();
    }
    if (speakingPhase === "recording" && recordSeconds > 0) {
      const timer = window.setTimeout(() => setRecordSeconds((current) => current - 1), 1000);
      return () => window.clearTimeout(timer);
    }
    if (speakingPhase === "recording" && recordSeconds === 0) {
      stopRecording();
    }
  }, [speakingPhase, prepSeconds, recordSeconds]);

  const questionSpeechText = (item?: SpeakingQuestion) => {
    if (!item) return "";
    return [item.prompt, item.cue_points].filter(Boolean).join(". ");
  };

  const speakQuestion = (item = question) => {
    if (!item || !window.speechSynthesis) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(questionSpeechText(item));
    utterance.lang = "en-US";
    utterance.rate = 0.88;
    window.speechSynthesis.speak(utterance);
  };

  const recommendQuestion = async () => {
    setLoading(true);
    try {
      const next = await client.recommendSpeakingQuestion("Part 2");
      setQuestion(next);
      setLatestFeedback("");
      setTranscript("");
      setAudioBlob(undefined);
      setAudioUrl("");
      setSpeakingPhase("idle");
      speakQuestion(next);
    } catch {
      antdMessage.warning("暂无口语题，请先导入口语题库");
      setImportOpen(true);
    } finally {
      setLoading(false);
    }
  };

  const importQuestions = async () => {
    if (!questionBankText.trim()) return;
    setLoading(true);
    try {
      const created = await client.importSpeakingQuestions({ source_title: sourceTitle, content: questionBankText });
      antdMessage.success(`已导入 ${created.length} 道新题`);
      setQuestionBankText("");
      setImportOpen(false);
      await recommendQuestion();
    } finally {
      setLoading(false);
    }
  };

  const startSpeakingPractice = async () => {
    let trainingQuestion = question;
    if (!trainingQuestion) {
      setLoading(true);
      try {
        trainingQuestion = await client.recommendSpeakingQuestion("Part 2");
        setQuestion(trainingQuestion);
      } catch {
        antdMessage.warning("暂无口语题，请先导入口语题库");
        setImportOpen(true);
        setLoading(false);
        return;
      }
      setLoading(false);
    }
    setPrepSeconds(60);
    setRecordSeconds(120);
    setTranscript("");
    setLatestFeedback("");
    setAudioBlob(undefined);
    setAudioUrl("");
    setSpeakingPhase("prep");
    speakQuestion(trainingQuestion);
  };

  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      audioChunksRef.current = [];
      const recorder = new MediaRecorder(stream);
      recorderRef.current = recorder;
      recorder.ondataavailable = (event) => {
        if (event.data.size > 0) audioChunksRef.current.push(event.data);
      };
      recorder.onstop = () => {
        const blob = new Blob(audioChunksRef.current, { type: "audio/webm" });
        setAudioBlob(blob);
        stream.getTracks().forEach((track) => track.stop());
        setSpeakingPhase("review");
      };
      recorder.start();
      setSpeakingPhase("recording");
    } catch {
      antdMessage.error("无法访问麦克风，请检查浏览器权限");
      setSpeakingPhase("idle");
    }
  };

  const stopRecording = () => {
    const recorder = recorderRef.current;
    if (recorder && recorder.state !== "inactive") {
      recorder.stop();
    } else {
      setSpeakingPhase("review");
    }
  };

  const submitSpeakingSession = async () => {
    if (!question || !transcript.trim()) {
      antdMessage.warning("第一版还没有自动语音识别，请先填写本次口语转写文本");
      return;
    }
    setLoading(true);
    try {
      let uploadedAudioUrl = audioUrl;
      if (audioBlob && !uploadedAudioUrl) {
        uploadedAudioUrl = (await client.uploadSpeakingAudio(audioBlob)).audio_url;
        setAudioUrl(uploadedAudioUrl);
      }
      const usedSeconds = Math.max(0, 120 - recordSeconds);
      const session = await client.createSpeakingSession({
        question_id: question.id,
        transcript,
        duration_seconds: usedSeconds || 120,
        audio_url: uploadedAudioUrl
      });
      setLatestFeedback(session.feedback);
      setQuestion(session.question);
      await loadSpeakingSessions();
      antdMessage.success("口语训练记录已保存");
    } finally {
      setLoading(false);
    }
  };

  return (
    <Space direction="vertical" size="large" className="page">
      <div className="pageTitleRow">
        <div>
          <Typography.Title level={2}>口语训练</Typography.Title>
          <Typography.Text type="secondary">导入口语题库后，系统会随机优先抽取未练或练得少的 Part 2 题进行训练。</Typography.Text>
        </div>
        <Button icon={<ImagePlus size={16} />} onClick={() => setImportOpen(true)}>导入口语题库</Button>
      </div>

      <div className="speakingTrainer">
        <Card title="开始训练">
          <Space direction="vertical" size="middle" className="wide">
            <Space wrap>
              <Button type="primary" size="large" icon={<Mic size={16} />} onClick={startSpeakingPractice} loading={loading}>
                开始口语训练
              </Button>
              <Button icon={<Play size={16} />} onClick={recommendQuestion} loading={loading}>换一道题</Button>
              <Button icon={<Volume2 size={16} />} onClick={() => speakQuestion()} disabled={!question}>只听题目</Button>
            </Space>
            {question ? (
              <div className="speakingQuestionShell">
                <Space wrap>
                  <Tag color="blue">{question.part}</Tag>
                  <Tag>{question.topic}</Tag>
                  <Tag color={question.status === "practiced" ? "green" : "default"}>{question.practice_count ? `已练 ${question.practice_count} 次` : "未练"}</Tag>
                </Space>
                <Typography.Title level={4}>训练中不显示题目字幕</Typography.Title>
                <Typography.Text type="secondary">开始后系统会朗读题目，准备和录音阶段不显示完整题面。结束后再查看题目、填写转写并获取反馈。</Typography.Text>
                {speakingPhase !== "idle" ? (
                  <Space size="large" wrap>
                    <Statistic title="准备倒计时" value={prepSeconds} suffix="秒" />
                    <Statistic title="作答倒计时" value={recordSeconds} suffix="秒" />
                    <Tag color={speakingPhase === "recording" ? "red" : "blue"}>
                      {speakingPhase === "prep" ? "准备中" : speakingPhase === "recording" ? "录音中" : "等待反馈"}
                    </Tag>
                    <Button icon={<Square size={16} />} onClick={stopRecording} disabled={speakingPhase !== "recording"}>结束录音</Button>
                  </Space>
                ) : null}
              </div>
            ) : (
              <Empty description="还没有抽题，点击开始口语训练后会从题库抽取" />
            )}
          </Space>
        </Card>

        <Card title="训练反馈">
          <Space direction="vertical" size="middle" className="wide">
            {question && speakingPhase === "review" ? (
              <div className="speakingPromptPreview">
                <Typography.Text strong>{question.prompt}</Typography.Text>
                {question.cue_points ? <Typography.Paragraph>{question.cue_points}</Typography.Paragraph> : null}
              </div>
            ) : null}
            {audioBlob ? <audio className="wide" controls src={URL.createObjectURL(audioBlob)} /> : null}
            <Input.TextArea
              rows={6}
              value={transcript}
              onChange={(event) => setTranscript(event.target.value)}
              placeholder="第一版暂不自动语音识别。录完后把你的英文回答转写粘贴到这里，再让 AI 给反馈。"
            />
            <Button type="primary" onClick={submitSpeakingSession} loading={loading} disabled={!question}>提交并生成反馈</Button>
            {latestFeedback ? <div className="speakingFeedback">{latestFeedback}</div> : null}
          </Space>
        </Card>

        <Card title="口语训练记录">
          <List
            dataSource={speakingSessions}
            locale={{ emptyText: "暂无口语训练记录" }}
            renderItem={(item) => (
              <List.Item>
                <Space direction="vertical" className="wide">
                  <Space wrap>
                    <Typography.Text strong>{item.question.title}</Typography.Text>
                    <Tag>{dayjs(item.created_at).format("MM-DD HH:mm")}</Tag>
                    <Tag>{item.duration_seconds} 秒</Tag>
                    {item.issue_tags ? <Tag color="orange">{item.issue_tags}</Tag> : null}
                  </Space>
                  <Typography.Text type="secondary">{item.next_drill}</Typography.Text>
                </Space>
              </List.Item>
            )}
          />
        </Card>
      </div>

      <Modal
        title="导入口语题库"
        open={importOpen}
        onOk={importQuestions}
        onCancel={() => setImportOpen(false)}
        confirmLoading={loading}
        width={760}
      >
        <Space direction="vertical" className="wide">
          <Input value={sourceTitle} onChange={(event) => setSourceTitle(event.target.value)} placeholder="资料名称" />
          <Input.TextArea
            rows={14}
            value={questionBankText}
            onChange={(event) => setQuestionBankText(event.target.value)}
            placeholder={"粘贴近几个月口语题库。支持 Part 1/2/3、Topic、Describe...、You should say... 等常见格式。"}
          />
        </Space>
      </Modal>
    </Space>
  );
}
