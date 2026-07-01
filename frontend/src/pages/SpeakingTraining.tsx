import { Button, Card, Empty, Input, List, Modal, Select, Segmented, Space, Statistic, Tabs, Tag, Typography, message as antdMessage } from "antd";
import dayjs from "dayjs";
import { ImagePlus, Mic, Play, Square, Volume2, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { client } from "../api/client";
import type { SpeakingQuestion, SpeakingQuestionPreviewItem, SpeakingSession, SpeakingTranscription } from "../types";

type SpeakingPhase = "idle" | "prep" | "recording" | "review";

const getSpeakingTiming = (item?: SpeakingQuestion) => {
  if (item?.part === "Part 2") return { prepSeconds: 60, recordSeconds: 120 };
  return { prepSeconds: 0, recordSeconds: 45 };
};

export function SpeakingTraining() {
  const [question, setQuestion] = useState<SpeakingQuestion>();
  const [questions, setQuestions] = useState<SpeakingQuestion[]>([]);
  const [questionTotal, setQuestionTotal] = useState(0);
  const [questionPage, setQuestionPage] = useState(1);
  const [questionPageSize, setQuestionPageSize] = useState(10);
  const [speakingSessions, setSpeakingSessions] = useState<SpeakingSession[]>([]);
  const [importOpen, setImportOpen] = useState(false);
  const [questionDetail, setQuestionDetail] = useState<SpeakingQuestion>();
  const [selectedPart, setSelectedPart] = useState<string>("全部");
  const [sourceTitle, setSourceTitle] = useState("近期雅思口语题库");
  const [questionBankText, setQuestionBankText] = useState("");
  const [previewItems, setPreviewItems] = useState<SpeakingQuestionPreviewItem[]>([]);
  const [importStep, setImportStep] = useState<"paste" | "preview">("paste");
  const [speakingPhase, setSpeakingPhase] = useState<SpeakingPhase>("idle");
  const [prepSeconds, setPrepSeconds] = useState(0);
  const [recordSeconds, setRecordSeconds] = useState(45);
  const [transcript, setTranscript] = useState("");
  const [audioBlob, setAudioBlob] = useState<Blob>();
  const [audioUrl, setAudioUrl] = useState("");
  const [transcription, setTranscription] = useState<SpeakingTranscription>();
  const [latestFeedback, setLatestFeedback] = useState("");
  const [loading, setLoading] = useState(false);
  const audioContextRef = useRef<AudioContext | null>(null);
  const processorRef = useRef<ScriptProcessorNode | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const audioBuffersRef = useRef<Float32Array[]>([]);
  const dailyStartedRef = useRef(false);
  const [searchParams] = useSearchParams();

  const activePart = selectedPart === "全部" ? undefined : selectedPart;
  const canInterrupt = speakingPhase !== "idle" || Boolean(audioBlob) || Boolean(transcript);

  const loadSpeakingSessions = () => client.getSpeakingSessions().then(setSpeakingSessions);
  const loadQuestions = (page = questionPage, pageSize = questionPageSize) =>
    client
      .getSpeakingQuestions({ ...(activePart ? { part: activePart } : {}), page, page_size: pageSize })
      .then((result) => {
        setQuestions(result.items);
        setQuestionTotal(result.total);
        setQuestionPage(result.page);
        setQuestionPageSize(result.page_size);
      });

  useEffect(() => {
    loadSpeakingSessions();
    loadQuestions();
  }, []);

  useEffect(() => {
    loadQuestions(1, questionPageSize);
  }, [selectedPart]);

  useEffect(() => {
    if (searchParams.get("daily") === "1" && !dailyStartedRef.current) {
      dailyStartedRef.current = true;
      startSpeakingPractice();
    }
  }, [searchParams]);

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
      const next = await client.recommendSpeakingQuestion(activePart);
      setQuestion(next);
      setLatestFeedback("");
      setTranscript("");
      setAudioBlob(undefined);
      setAudioUrl("");
      setTranscription(undefined);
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
    if (!previewItems.length) return;
    setLoading(true);
    try {
      const created = await client.importSpeakingQuestionPreview(previewItems);
      antdMessage.success(`已导入 ${created.length} 道新题`);
      setQuestionBankText("");
      setPreviewItems([]);
      setImportStep("paste");
      setImportOpen(false);
      await loadQuestions(1, questionPageSize);
      await recommendQuestion();
    } finally {
      setLoading(false);
    }
  };

  const previewQuestions = async () => {
    if (!questionBankText.trim()) return;
    setLoading(true);
    try {
      const items = await client.previewSpeakingQuestions({ source_title: sourceTitle, content: questionBankText });
      setPreviewItems(items);
      setImportStep("preview");
      if (!items.length) antdMessage.warning("没有识别出口语题，请检查文本格式");
    } finally {
      setLoading(false);
    }
  };

  const updatePreviewItem = (index: number, patch: Partial<SpeakingQuestionPreviewItem>) => {
    setPreviewItems((current) => current.map((item, itemIndex) => (itemIndex === index ? { ...item, ...patch } : item)));
  };

  const removePreviewItem = (index: number) => {
    setPreviewItems((current) => current.filter((_, itemIndex) => itemIndex !== index));
  };

  const startSpeakingPractice = async () => {
    let trainingQuestion = question;
    if (trainingQuestion?.part === "Part 3") {
      trainingQuestion = undefined;
      setQuestion(undefined);
      antdMessage.info("Part 3 会作为 Part 2 延伸题保留，不单独抽题训练");
    }
    if (!trainingQuestion) {
      setLoading(true);
      try {
        trainingQuestion = await client.recommendSpeakingQuestion(activePart);
        setQuestion(trainingQuestion);
      } catch {
        antdMessage.warning("暂无口语题，请先导入口语题库");
        setImportOpen(true);
        setLoading(false);
        return;
      }
      setLoading(false);
    }
    const timing = getSpeakingTiming(trainingQuestion);
    setPrepSeconds(timing.prepSeconds);
    setRecordSeconds(timing.recordSeconds);
    setTranscript("");
    setLatestFeedback("");
    setAudioBlob(undefined);
    setAudioUrl("");
    setTranscription(undefined);
    setSpeakingPhase("prep");
    speakQuestion(trainingQuestion);
  };

  const encodeWav = (buffers: Float32Array[], inputSampleRate: number) => {
    const inputLength = buffers.reduce((sum, buffer) => sum + buffer.length, 0);
    const input = new Float32Array(inputLength);
    let offset = 0;
    buffers.forEach((buffer) => {
      input.set(buffer, offset);
      offset += buffer.length;
    });

    const outputSampleRate = 16000;
    const ratio = inputSampleRate / outputSampleRate;
    const outputLength = Math.floor(input.length / ratio);
    const output = new Int16Array(outputLength);
    for (let i = 0; i < outputLength; i += 1) {
      const sample = input[Math.floor(i * ratio)] ?? 0;
      output[i] = Math.max(-1, Math.min(1, sample)) * 0x7fff;
    }

    const buffer = new ArrayBuffer(44 + output.length * 2);
    const view = new DataView(buffer);
    const writeString = (position: number, value: string) => {
      for (let i = 0; i < value.length; i += 1) view.setUint8(position + i, value.charCodeAt(i));
    };
    writeString(0, "RIFF");
    view.setUint32(4, 36 + output.length * 2, true);
    writeString(8, "WAVE");
    writeString(12, "fmt ");
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true);
    view.setUint16(22, 1, true);
    view.setUint32(24, outputSampleRate, true);
    view.setUint32(28, outputSampleRate * 2, true);
    view.setUint16(32, 2, true);
    view.setUint16(34, 16, true);
    writeString(36, "data");
    view.setUint32(40, output.length * 2, true);
    for (let i = 0; i < output.length; i += 1) {
      view.setInt16(44 + i * 2, output[i], true);
    }
    return new Blob([view], { type: "audio/wav" });
  };

  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const AudioContextCtor = window.AudioContext || (window as any).webkitAudioContext;
      const context = new AudioContextCtor();
      const source = context.createMediaStreamSource(stream);
      const processor = context.createScriptProcessor(4096, 1, 1);
      audioBuffersRef.current = [];
      processor.onaudioprocess = (event) => {
        audioBuffersRef.current.push(new Float32Array(event.inputBuffer.getChannelData(0)));
      };
      source.connect(processor);
      processor.connect(context.destination);
      streamRef.current = stream;
      audioContextRef.current = context;
      processorRef.current = processor;
      setSpeakingPhase("recording");
    } catch {
      antdMessage.error("无法访问麦克风，请检查浏览器权限");
      setSpeakingPhase("idle");
    }
  };

  const stopRecording = () => {
    processorRef.current?.disconnect();
    processorRef.current = null;
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    const context = audioContextRef.current;
    if (context) {
      const blob = encodeWav(audioBuffersRef.current, context.sampleRate);
      setAudioBlob(blob);
      context.close();
      audioContextRef.current = null;
    }
    setSpeakingPhase("review");
  };

  const interruptPractice = () => {
    window.speechSynthesis?.cancel();
    processorRef.current?.disconnect();
    processorRef.current = null;
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    audioContextRef.current?.close();
    audioContextRef.current = null;
    audioBuffersRef.current = [];
    const timing = getSpeakingTiming(question);
    setPrepSeconds(timing.prepSeconds);
    setRecordSeconds(timing.recordSeconds);
    setTranscript("");
    setAudioBlob(undefined);
    setAudioUrl("");
    setTranscription(undefined);
    setLatestFeedback("");
    setSpeakingPhase("idle");
    if (searchParams.get("daily") === "1") {
      void client.interruptDailyFocus();
    }
    antdMessage.info("已中断本次训练，未保存记录");
  };

  const ensureUploadedAudio = async () => {
    if (audioUrl) return audioUrl;
    if (!audioBlob) return "";
    const uploaded = await client.uploadSpeakingAudio(audioBlob);
    setAudioUrl(uploaded.audio_url);
    return uploaded.audio_url;
  };

  const transcribeRecording = async () => {
    if (!audioBlob && !audioUrl) {
      antdMessage.warning("请先完成录音");
      return;
    }
    setLoading(true);
    try {
      const uploadedAudioUrl = await ensureUploadedAudio();
      const timing = getSpeakingTiming(question);
      const usedSeconds = Math.max(0, timing.recordSeconds - recordSeconds) || timing.recordSeconds;
      const result = await client.transcribeSpeakingAudio({ audio_url: uploadedAudioUrl, duration_seconds: usedSeconds });
      setTranscription(result);
      setTranscript(result.transcript);
      antdMessage.success("自动转写完成");
    } catch {
      antdMessage.error("自动转写失败，请检查录音或稍后重试");
    } finally {
      setLoading(false);
    }
  };

  const submitSpeakingSession = async () => {
    if (!question) return;
    if (!transcript.trim() && !audioBlob && !audioUrl) {
      antdMessage.warning("请先完成录音");
      return;
    }
    setLoading(true);
    try {
      const uploadedAudioUrl = await ensureUploadedAudio();
      const timing = getSpeakingTiming(question);
      const usedSeconds = Math.max(0, timing.recordSeconds - recordSeconds);
      const session = await client.createSpeakingSession({
        question_id: question.id,
        transcript,
        transcript_timestamps: transcription?.transcript_timestamps,
        duration_seconds: usedSeconds || timing.recordSeconds,
        audio_url: uploadedAudioUrl,
        speech_rate_wpm: transcription?.speech_rate_wpm,
        pause_count: transcription?.pause_count,
        max_pause_ms: transcription?.max_pause_ms
      });
      setLatestFeedback(session.feedback);
      setQuestion(session.question);
      setTranscription({
        transcript: session.transcript,
        transcript_timestamps: session.transcript_timestamps,
        speech_rate_wpm: session.speech_rate_wpm,
        pause_count: session.pause_count,
        max_pause_ms: session.max_pause_ms
      });
      await loadSpeakingSessions();
      await loadQuestions(questionPage, questionPageSize);
      if (searchParams.get("daily") === "1") {
        await client.completeDailyFocus();
      }
      antdMessage.success("口语训练记录已保存");
    } catch {
      antdMessage.error("口语反馈生成失败，请检查录音或转写文本");
    } finally {
      setLoading(false);
    }
  };

  return (
    <Space direction="vertical" size="large" className="page">
      <div className="pageTitleRow">
        <div>
          <Typography.Title level={2}>口语训练</Typography.Title>
          <Typography.Text type="secondary">导入口语题库后，系统会从 Part 1 / Part 2 里优先抽取未练或练得少的题；Part 3 作为 Part 2 延伸题保留。</Typography.Text>
        </div>
        <Space>
          <Segmented
            value={selectedPart}
            onChange={(value) => setSelectedPart(value as string)}
            options={["全部", "Part 1", "Part 2"]}
          />
          <Button icon={<ImagePlus size={16} />} onClick={() => setImportOpen(true)}>导入口语题库</Button>
        </Space>
      </div>

      <Card className="speakingWorkspace">
        <div className="speakingPracticeGrid">
          <div className="speakingPracticeMain">
            <Space direction="vertical" size="large" className="wide">
              <Space wrap>
                <Button type="primary" size="large" icon={<Mic size={16} />} onClick={startSpeakingPractice} loading={loading}>
                  开始口语训练
                </Button>
                <Button icon={<Play size={16} />} onClick={recommendQuestion} loading={loading}>换一道题</Button>
                <Button icon={<Volume2 size={16} />} onClick={() => speakQuestion()} disabled={!question}>只听题目</Button>
                <Button danger icon={<X size={16} />} onClick={interruptPractice} disabled={!canInterrupt}>中断本次训练</Button>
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
                  <div className="speakingTimerRow">
                    <Statistic title="准备倒计时" value={prepSeconds} suffix="秒" />
                    <Statistic title="作答倒计时" value={recordSeconds} suffix="秒" />
                    <Tag color={speakingPhase === "recording" ? "red" : speakingPhase === "idle" ? "default" : "blue"}>
                      {speakingPhase === "idle" ? "未开始" : speakingPhase === "prep" ? "准备中" : speakingPhase === "recording" ? "录音中" : "等待反馈"}
                    </Tag>
                    <Button icon={<Square size={16} />} onClick={stopRecording} disabled={speakingPhase !== "recording"}>结束录音</Button>
                  </div>
                </div>
              ) : (
                <div className="speakingEmptyState">
                  <Empty description="点击开始口语训练后，系统会从当前 Part 范围里抽取一道题" />
                </div>
              )}
            </Space>
          </div>
          <div className="speakingReviewPanel">
            <Typography.Title level={4}>训练反馈</Typography.Title>
            <Space direction="vertical" size="middle" className="wide">
              {question && speakingPhase === "review" ? (
                <div className="speakingPromptPreview">
                  <Typography.Text strong>{question.prompt}</Typography.Text>
                  {question.cue_points ? <Typography.Paragraph>{question.cue_points}</Typography.Paragraph> : null}
                </div>
              ) : null}
              {audioBlob ? <audio className="wide" controls src={URL.createObjectURL(audioBlob)} /> : null}
              <Input.TextArea
                rows={5}
                value={transcript}
                onChange={(event) => setTranscript(event.target.value)}
                placeholder="录音结束后点击自动转写。你也可以在这里手动修正转写文本。"
              />
              {transcription ? (
                <Space wrap>
                  <Tag color="blue">语速 {transcription.speech_rate_wpm ?? "未知"} WPM</Tag>
                  <Tag color={transcription.pause_count >= 3 ? "orange" : "green"}>长停顿 {transcription.pause_count} 次</Tag>
                  <Tag>最长停顿 {Math.round(transcription.max_pause_ms / 1000)} 秒</Tag>
                </Space>
              ) : null}
              <Space wrap>
                <Button onClick={transcribeRecording} loading={loading} disabled={!audioBlob && !audioUrl}>自动转写并分析停顿</Button>
                <Button type="primary" onClick={submitSpeakingSession} loading={loading} disabled={!question}>提交并生成反馈</Button>
              </Space>
              {latestFeedback ? <div className="speakingFeedback">{latestFeedback}</div> : null}
            </Space>
          </div>
        </div>
      </Card>

      <Card className="speakingLibraryCard">
        <Tabs
          items={[
            {
              key: "questions",
              label: `题库 ${questionTotal}`,
              children: (
                <List
                  dataSource={questions}
                  locale={{ emptyText: "暂无题目，先导入口语题库" }}
                  pagination={{
                    current: questionPage,
                    pageSize: questionPageSize,
                    total: questionTotal,
                    showSizeChanger: true,
                    pageSizeOptions: [10, 20, 50],
                    showTotal: (total) => `共 ${total} 道题`,
                    onChange: (page, pageSize) => loadQuestions(page, pageSize)
                  }}
                  renderItem={(item) => (
                    <List.Item
                      actions={[
                        <Button type="link" onClick={() => setQuestionDetail(item)} key="detail">查看</Button>,
                        <Button
                          type="link"
                          disabled={item.part === "Part 3"}
                          onClick={() => { setQuestion(item); speakQuestion(item); }}
                          key="practice"
                        >
                          {item.part === "Part 3" ? "延伸题" : "练这题"}
                        </Button>
                      ]}
                    >
                      <Space direction="vertical" className="wide">
                        <Space wrap>
                          <Typography.Text strong>{item.title}</Typography.Text>
                          <Tag color="blue">{item.part}</Tag>
                          <Tag>{item.topic}</Tag>
                          <Tag color={item.status === "practiced" ? "green" : "default"}>{item.practice_count ? `已练 ${item.practice_count} 次` : "未练"}</Tag>
                        </Space>
                        <Typography.Text type="secondary">
                          {item.source_title || "未标注来源"}{item.last_practiced_at ? ` · 上次练习 ${dayjs(item.last_practiced_at).format("MM-DD HH:mm")}` : ""}
                        </Typography.Text>
                      </Space>
                    </List.Item>
                  )}
                />
              )
            },
            {
              key: "records",
              label: `记录 ${speakingSessions.length}`,
              children: (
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
                          {item.speech_rate_wpm ? <Tag color="blue">{item.speech_rate_wpm} WPM</Tag> : null}
                          {item.pause_count ? <Tag color="orange">停顿 {item.pause_count} 次</Tag> : null}
                          {item.issue_tags ? <Tag color="orange">{item.issue_tags}</Tag> : null}
                        </Space>
                        <Typography.Text type="secondary">{item.next_drill}</Typography.Text>
                      </Space>
                    </List.Item>
                  )}
                />
              )
            }
          ]}
        />
      </Card>

      <Modal
        title="导入口语题库"
        open={importOpen}
        okText={importStep === "paste" ? "生成预览" : "确认导入"}
        onOk={importStep === "paste" ? previewQuestions : importQuestions}
        onCancel={() => {
          setImportOpen(false);
          setImportStep("paste");
          setPreviewItems([]);
        }}
        confirmLoading={loading}
        width={920}
      >
        {importStep === "paste" ? (
          <Space direction="vertical" className="wide">
            <Input value={sourceTitle} onChange={(event) => setSourceTitle(event.target.value)} placeholder="资料名称" />
            <Input.TextArea
              rows={14}
              value={questionBankText}
              onChange={(event) => setQuestionBankText(event.target.value)}
              placeholder={"粘贴近几个月口语题库。支持 Part 1/2/3、Topic、Describe...、You should say... 等常见格式。"}
            />
          </Space>
        ) : (
          <Space direction="vertical" className="wide">
            <Space>
              <Button onClick={() => setImportStep("paste")}>返回修改原文</Button>
              <Typography.Text type="secondary">请确认系统切分结果；Part、Topic、题目和提示点都可以直接修改。</Typography.Text>
            </Space>
            <List
              dataSource={previewItems}
              locale={{ emptyText: "暂无可导入题目" }}
              renderItem={(item, index) => (
                <List.Item
                  actions={[
                    <Button danger type="link" onClick={() => removePreviewItem(index)} key="remove">移除</Button>
                  ]}
                >
                  <Space direction="vertical" className="wide">
                    <Space wrap>
                      <Select
                        value={item.part}
                        onChange={(value) => updatePreviewItem(index, { part: value })}
                        options={["Part 1", "Part 2", "Part 3"].map((value) => ({ label: value, value }))}
                        style={{ width: 110 }}
                      />
                      <Input
                        value={item.topic}
                        onChange={(event) => updatePreviewItem(index, { topic: event.target.value })}
                        placeholder="Topic"
                        style={{ width: 180 }}
                      />
                      <Input
                        value={item.source_title}
                        onChange={(event) => updatePreviewItem(index, { source_title: event.target.value })}
                        placeholder="来源"
                        style={{ width: 180 }}
                      />
                    </Space>
                    <Input
                      value={item.prompt}
                      onChange={(event) => updatePreviewItem(index, { prompt: event.target.value, title: event.target.value.slice(0, 120) })}
                      placeholder="题目"
                    />
                    <Input.TextArea
                      rows={3}
                      value={item.cue_points}
                      onChange={(event) => updatePreviewItem(index, { cue_points: event.target.value })}
                      placeholder="Part 2 提示点，可为空"
                    />
                  </Space>
                </List.Item>
              )}
            />
          </Space>
        )}
      </Modal>
      <Modal
        title="口语题目详情"
        open={Boolean(questionDetail)}
        onCancel={() => setQuestionDetail(undefined)}
        footer={null}
      >
        {questionDetail ? (
          <Space direction="vertical" className="wide">
            <Space wrap>
              <Tag color="blue">{questionDetail.part}</Tag>
              <Tag>{questionDetail.topic}</Tag>
              <Tag>{questionDetail.practice_count ? `已练 ${questionDetail.practice_count} 次` : "未练"}</Tag>
            </Space>
            <Typography.Title level={4}>{questionDetail.prompt}</Typography.Title>
            {questionDetail.cue_points ? <Typography.Paragraph className="speakingFeedback">{questionDetail.cue_points}</Typography.Paragraph> : null}
            <Typography.Text type="secondary">来源：{questionDetail.source_title || "未标注"}</Typography.Text>
          </Space>
        ) : null}
      </Modal>
    </Space>
  );
}
