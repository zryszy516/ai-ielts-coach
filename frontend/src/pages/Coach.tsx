import { Button, Card, DatePicker, Empty, Input, List, Modal, Segmented, Space, Statistic, Tag, Typography, Upload, message as antdMessage } from "antd";
import type { UploadFile } from "antd/es/upload/interface";
import type { Dayjs } from "dayjs";
import dayjs from "dayjs";
import { FilePenLine, ImagePlus, Mic, Play, Send, Square, Volume2, X } from "lucide-react";
import type { ReactNode } from "react";
import { useEffect, useRef, useState } from "react";
import { client } from "../api/client";
import { useAppStore } from "../store/appStore";
import type { SpeakingQuestion, SpeakingSession } from "../types";

type ChatLine = { role: "user" | "coach"; text: string };
type CoachMode = "coach" | "writing_correction";
type CoachModule = "chat" | "speaking";
type SpeakingPhase = "idle" | "prep" | "recording" | "review";
const greeting: ChatLine = {
  role: "coach",
  text: "你可以问我：现在该重点练什么、最近记录有什么问题，或者下周如何安排雅思备考。"
};

export function Coach() {
  const [message, setMessage] = useState("");
  const [lines, setLines] = useState<ChatLine[]>([greeting]);
  const [selectedDate, setSelectedDate] = useState<Dayjs | null>(dayjs());
  const [availableDates, setAvailableDates] = useState<string[]>([]);
  const [imageUrl, setImageUrl] = useState("");
  const [fileList, setFileList] = useState<UploadFile[]>([]);
  const [mode, setMode] = useState<CoachMode>("coach");
  const [module, setModule] = useState<CoachModule>("chat");
  const [loading, setLoading] = useState(false);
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
  const chatEndRef = useRef<HTMLDivElement | null>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);
  const setUser = useAppStore((state) => state.setUser);

  const selectedDateText = selectedDate?.format("YYYY-MM-DD") ?? dayjs().format("YYYY-MM-DD");
  const todayText = dayjs().format("YYYY-MM-DD");

  const loadDates = () => client.getCoachMessageDates().then(setAvailableDates);

  const loadMessages = async (dateText = selectedDateText) => {
    const messages = await client.getCoachMessages({ chat_date: dateText });
    setLines(messages.length ? messages.map((item) => ({ role: item.role, text: item.content })) : [greeting]);
  };

  useEffect(() => {
    loadDates();
  }, []);

  useEffect(() => {
    loadMessages(selectedDateText);
  }, [selectedDateText]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [lines]);

  const loadSpeakingSessions = () => client.getSpeakingSessions().then(setSpeakingSessions);

  useEffect(() => {
    loadSpeakingSessions();
  }, []);

  useEffect(() => {
    if (module !== "speaking") return;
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
  }, [module, speakingPhase, prepSeconds, recordSeconds]);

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
    if (!question) {
      await recommendQuestion();
      return;
    }
    setPrepSeconds(60);
    setRecordSeconds(120);
    setTranscript("");
    setLatestFeedback("");
    setAudioBlob(undefined);
    setAudioUrl("");
    setSpeakingPhase("prep");
    speakQuestion(question);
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

  const send = async () => {
    if (loading) return;
    if (!message.trim()) return;
    const text = message.trim();
    const sendMode: CoachMode = mode === "writing_correction" || /帮我批改|批改|改作文|作文批改/.test(text) ? "writing_correction" : "coach";
    if (sendMode === "writing_correction" && mode !== "writing_correction") {
      setMode("writing_correction");
    }
    const attachedImage = imageUrl;
    if (selectedDateText !== todayText) {
      setSelectedDate(dayjs());
    }
    let coachText = "";
    setLines((current) => (current.length === 1 && current[0] === greeting ? [{ role: "user", text }] : [...current, { role: "user", text }]));
    setMessage("");
    setLoading(true);
    setLines((current) => [...current, { role: "coach", text: "" }]);
    try {
      await client.streamCoach(text, (delta) => {
        coachText += delta;
        setLines((current) =>
          current.map((line, index) => (index === current.length - 1 ? { ...line, text: line.text + delta } : line))
        );
      }, attachedImage, sendMode);
      setImageUrl("");
      setFileList([]);
      if (coachText.includes("已确认并更新用户画像")) {
        const updatedProfile = await client.getProfile();
        setUser(updatedProfile);
      }
      await loadDates();
      await loadMessages(todayText);
    } catch {
      antdMessage.error("AI 教练暂时不可用，请稍后再试");
      setLines((current) =>
        current.map((line, index) =>
          index === current.length - 1 ? { ...line, text: coachText || "AI 教练暂时不可用，请稍后再试。" } : line
        )
      );
    } finally {
      setLoading(false);
    }
  };

  const availableDateSet = new Set([...availableDates, todayText]);

  const renderDateCell = (current: Dayjs | string | number, info: { originNode: ReactNode; type: string }) => {
    if (info.type !== "date") return info.originNode;
    if (typeof current === "string" || typeof current === "number") return info.originNode;
    const enabled = availableDateSet.has(current.format("YYYY-MM-DD"));
    return <div className={enabled ? "recordDateCell available" : "recordDateCell unavailable"}>{current.date()}</div>;
  };

  const uploadCoachImage = async (file: File) => {
    setLoading(true);
    try {
      const result = await client.uploadWritingImage(file);
      setImageUrl(result.image_url);
      setFileList([{ uid: result.image_url, name: file.name, status: "done" }]);
      antdMessage.success("图片附件已上传，将随本次写作批改保存");
    } finally {
      setLoading(false);
    }
    return false;
  };

  return (
    <div className="page coachPage">
      <div className="pageTitleRow">
        <div>
          <Typography.Title level={2}>AI 教练</Typography.Title>
          <Typography.Text type="secondary">结合用户画像、学习记录、词汇记忆和近期聊天生成个性化备考建议。</Typography.Text>
        </div>
        <Space>
          <Segmented
            value={module}
            onChange={(value) => setModule(value as CoachModule)}
            options={[
              { label: "教练聊天", value: "chat" },
              { label: "口语训练", value: "speaking" }
            ]}
          />
          {module === "chat" ? (
            <DatePicker
              allowClear={false}
              value={selectedDate}
              onChange={setSelectedDate}
              disabledDate={(current) => !availableDateSet.has(current.format("YYYY-MM-DD"))}
              cellRender={renderDateCell}
            />
          ) : null}
        </Space>
      </div>
      {module === "chat" ? (
        <>
          <Card className="chatPanel">
            <Space direction="vertical" className="chatLines">
              {lines.map((line, index) => (
                <div className={`bubble ${line.role}`} key={`${line.role}-${index}`}>{line.text || "..."}</div>
              ))}
              <div ref={chatEndRef} />
            </Space>
          </Card>
          <div className="coachInputBar">
            <div className="coachAttachmentBar">
              <Button
                type={mode === "writing_correction" ? "primary" : "default"}
                icon={<FilePenLine size={16} />}
                onClick={() => setMode((current) => (current === "writing_correction" ? "coach" : "writing_correction"))}
              >
                写作批改
              </Button>
              <Upload
                accept="image/*"
                maxCount={1}
                fileList={fileList}
                beforeUpload={uploadCoachImage}
                onRemove={() => {
                  setImageUrl("");
                  setFileList([]);
                }}
                showUploadList={false}
              >
                <Button icon={<ImagePlus size={16} />} disabled={loading}>上传写作图片</Button>
              </Upload>
              {imageUrl && (
                <Tag
                  color="blue"
                  closable
                  closeIcon={<X size={12} />}
                  onClose={() => {
                    setImageUrl("");
                    setFileList([]);
                  }}
                >
                  已附加图片
                </Tag>
              )}
            </div>
            <Input.Search
              size="large"
              value={message}
              onChange={(event) => setMessage(event.target.value)}
              onSearch={send}
              disabled={loading}
              enterButton={<Button type="primary" icon={<Send size={16} />} loading={loading}>Send</Button>}
              placeholder="为什么我阅读判断题总是错？"
              addonBefore={mode === "writing_correction" ? <Tag color="purple">写作批改模式</Tag> : undefined}
            />
          </div>
        </>
      ) : (
        <div className="speakingTrainer">
          <Card title="IELTS Speaking Part 2 训练">
            <Space direction="vertical" size="middle" className="wide">
              <Space wrap>
                <Button icon={<ImagePlus size={16} />} onClick={() => setImportOpen(true)}>导入口语题库</Button>
                <Button icon={<Play size={16} />} onClick={recommendQuestion} loading={loading}>推荐未练题</Button>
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
                  <Typography.Text type="secondary">点击开始后系统会朗读题目，准备和录音阶段不显示完整题面。结束后再查看题目、填写转写并获取反馈。</Typography.Text>
                  <Space className="actions" wrap>
                    <Button type="primary" icon={<Mic size={16} />} onClick={startSpeakingPractice} disabled={speakingPhase === "prep" || speakingPhase === "recording"}>
                      开始 1+2 分钟训练
                    </Button>
                    <Button icon={<Square size={16} />} onClick={stopRecording} disabled={speakingPhase !== "recording"}>结束录音</Button>
                  </Space>
                  {speakingPhase !== "idle" ? (
                    <Space size="large" wrap>
                      <Statistic title="准备倒计时" value={prepSeconds} suffix="秒" />
                      <Statistic title="作答倒计时" value={recordSeconds} suffix="秒" />
                      <Tag color={speakingPhase === "recording" ? "red" : "blue"}>
                        {speakingPhase === "prep" ? "准备中" : speakingPhase === "recording" ? "录音中" : "等待反馈"}
                      </Tag>
                    </Space>
                  ) : null}
                </div>
              ) : (
                <Empty description="还没有选择口语题，先导入题库或推荐未练题" />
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
          <Card title="最近口语训练记录">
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
        </div>
      )}
    </div>
  );
}
