import { Button, Card, DatePicker, Input, Space, Tag, Typography, Upload, message as antdMessage } from "antd";
import type { UploadFile } from "antd/es/upload/interface";
import type { Dayjs } from "dayjs";
import dayjs from "dayjs";
import { FilePenLine, ImagePlus, Mic, Send, X } from "lucide-react";
import type { ReactNode } from "react";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { client } from "../api/client";
import { useAppStore } from "../store/appStore";

type ChatLine = { role: "user" | "coach"; text: string };
type CoachMode = "coach" | "writing_correction";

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
  const [loading, setLoading] = useState(false);
  const chatEndRef = useRef<HTMLDivElement | null>(null);
  const setUser = useAppStore((state) => state.setUser);
  const navigate = useNavigate();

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
        <DatePicker
          allowClear={false}
          value={selectedDate}
          onChange={setSelectedDate}
          disabledDate={(current) => !availableDateSet.has(current.format("YYYY-MM-DD"))}
          cellRender={renderDateCell}
        />
      </div>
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
          <Button icon={<Mic size={16} />} onClick={() => navigate("/speaking")}>开始口语训练</Button>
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
    </div>
  );
}
