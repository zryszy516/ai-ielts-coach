import { Button, Card, DatePicker, Form, Image, Input, Modal, Popconfirm, Select, Space, Statistic, Table, Tag, Typography, Upload, message } from "antd";
import type { ColumnsType } from "antd/es/table";
import type { UploadFile } from "antd/es/upload/interface";
import type { Dayjs } from "dayjs";
import { ImagePlus } from "lucide-react";
import type { ReactNode } from "react";
import { useEffect, useMemo, useState } from "react";
import { API_BASE_URL, client } from "../api/client";
import type { WritingCorrection as WritingCorrectionType } from "../types";

const taskCategories = ["大作文", "小作文"];
const questionTypes: Record<string, string[]> = {
  大作文: ["观点同意类", "讨论双方观点类", "利弊类", "问题解决类", "双问题类", "积极消极发展类"],
  小作文: ["折线图", "柱状图", "饼图", "表格", "地图", "流程图", "混合图表", "告知信", "邀请函", "投诉信", "请求信", "道歉信", "建议信", "申请信"]
};

const taskTypeFromCategory = (category: string) => (category === "小作文" ? "Task 1" : "Task 2");
const clientBaseUrl = () => API_BASE_URL.replace(/\/api$/, "");

const countWords = (text: string) => text.match(/\b[A-Za-z]+(?:[-'][A-Za-z]+)?\b/g)?.length ?? 0;
const taskRequirement = (taskType: string) => {
  const isTask1 = taskType === "Task 1";
  return {
    minWords: isTask1 ? 150 : 250,
    recommendedMinutes: isTask1 ? 20 : 40,
    firstCriterion: isTask1 ? "Task Achievement" : "Task Response"
  };
};

export function WritingCorrection() {
  const [form] = Form.useForm();
  const [records, setRecords] = useState<WritingCorrectionType[]>([]);
  const [selected, setSelected] = useState<WritingCorrectionType>();
  const [selectedDate, setSelectedDate] = useState<Dayjs | null>(null);
  const [categoryFilter, setCategoryFilter] = useState<string>();
  const [typeFilter, setTypeFilter] = useState<string>();
  const [imageUrl, setImageUrl] = useState("");
  const [fileList, setFileList] = useState<UploadFile[]>([]);
  const [loading, setLoading] = useState(false);
  const selectedCategory = Form.useWatch("task_category", form) || "大作文";

  const load = async () => {
    const data = await client.getWritingCorrections({ task_category: categoryFilter, question_type: typeFilter });
    setRecords(data);
  };

  useEffect(() => {
    load();
  }, [categoryFilter, typeFilter]);

  useEffect(() => {
    form.setFieldValue("task_type", taskTypeFromCategory(selectedCategory));
    const currentType = form.getFieldValue("question_type");
    if (!questionTypes[selectedCategory].includes(currentType)) {
      form.setFieldValue("question_type", questionTypes[selectedCategory][0]);
    }
  }, [selectedCategory, form]);

  const submit = async (values: { task_type: string; task_category: string; question_type: string; prompt: string; essay: string }) => {
    setLoading(true);
    try {
      const correction = await client.createWritingCorrection({
        ...values,
        task_type: taskTypeFromCategory(values.task_category),
        image_url: imageUrl
      });
      message.success("作文批改已完成并保存");
      form.resetFields();
      setImageUrl("");
      setFileList([]);
      setSelected(correction);
      await load();
    } finally {
      setLoading(false);
    }
  };

  const uploadImage = async (file: File) => {
    setLoading(true);
    try {
      const result = await client.uploadWritingImage(file);
      setImageUrl(result.image_url);
      setFileList([{ uid: result.image_url, name: file.name, status: "done", url: `${clientBaseUrl()}${result.image_url}` }]);
      message.success("题目图片已上传");
    } finally {
      setLoading(false);
    }
    return false;
  };

  const remove = async (record: WritingCorrectionType) => {
    await client.deleteWritingCorrection(record.id);
    message.success("写作批改记录已删除");
    setSelected(undefined);
    await load();
  };

  const recordDate = (record: WritingCorrectionType) => record.created_at.slice(0, 10);
  const availableDates = Array.from(new Set(records.map(recordDate)));
  const availableDateSet = new Set(availableDates);
  const filteredRecords = selectedDate
    ? records.filter((record) => recordDate(record) === selectedDate.format("YYYY-MM-DD"))
    : records;
  const filterQuestionOptions = useMemo(
    () => (categoryFilter ? questionTypes[categoryFilter] : Array.from(new Set(Object.values(questionTypes).flat()))),
    [categoryFilter]
  );

  const renderDateCell = (current: Dayjs | string | number, info: { originNode: ReactNode; type: string }) => {
    if (info.type !== "date") return info.originNode;
    if (typeof current === "string" || typeof current === "number") return info.originNode;
    const enabled = availableDateSet.has(current.format("YYYY-MM-DD"));
    return <div className={enabled ? "recordDateCell available" : "recordDateCell unavailable"}>{current.date()}</div>;
  };

  const columns: ColumnsType<WritingCorrectionType> = [
    { title: "日期", dataIndex: "created_at", render: (value) => new Date(value).toLocaleDateString() },
    { title: "作文标签", dataIndex: "task_category", render: (value) => <Tag color={value === "大作文" ? "purple" : "cyan"}>{value}</Tag> },
    { title: "具体类型", dataIndex: "question_type", render: (value) => <Tag color="blue">{value}</Tag> },
    { title: "预估分", dataIndex: "estimated_band", render: (value) => (value == null ? "-" : value) },
    { title: "题目", dataIndex: "prompt", render: (value) => <span className="compactText">{value}</span> },
    {
      title: "操作",
      width: 160,
      render: (_, record) => (
        <Space onClick={(event) => event.stopPropagation()}>
          <Button onClick={() => setSelected(record)}>查看</Button>
          <Popconfirm title="确认删除这条批改记录？" onConfirm={() => remove(record)}>
            <Button danger>删除</Button>
          </Popconfirm>
        </Space>
      )
    }
  ];

  return (
    <Space direction="vertical" size="large" className="page">
      <div>
        <Typography.Title level={2}>写作批改</Typography.Title>
        <Typography.Text type="secondary">提交 IELTS 作文后，系统会保存题目、原文、评价和可提升部分，方便后续复盘。</Typography.Text>
      </div>

      <Card title="提交作文">
        <Form layout="vertical" form={form} onFinish={submit} initialValues={{ task_category: "大作文", task_type: "Task 2", question_type: "观点同意类" }}>
          <div className="formGrid">
            <Form.Item label="作文标签" name="task_category" rules={[{ required: true }]}>
              <Select options={taskCategories.map((item) => ({ value: item, label: item }))} />
            </Form.Item>
            <Form.Item label="具体类型标签" name="question_type" rules={[{ required: true }]}>
              <Select options={questionTypes[selectedCategory].map((item) => ({ value: item, label: item }))} />
            </Form.Item>
            <Form.Item label="IELTS 任务" name="task_type">
              <Input disabled />
            </Form.Item>
            <Form.Item label="作文题目" name="prompt" rules={[{ required: true, message: "请输入作文题目" }]}>
              <Input placeholder="粘贴 IELTS Writing 题目" />
            </Form.Item>
          </div>
          <Form.Item label="题目/图表图片附件">
            <Upload
              accept="image/*"
              listType="picture"
              maxCount={1}
              fileList={fileList}
              beforeUpload={uploadImage}
              onRemove={() => {
                setImageUrl("");
                setFileList([]);
              }}
            >
              <Button icon={<ImagePlus size={16} />}>上传图片附件</Button>
            </Upload>
            <Typography.Text type="secondary">当前阶段图片只作为记录附件保存，AI 批改仍基于你填写的文字题目/图表描述。</Typography.Text>
          </Form.Item>
          <Form.Item label="我的作文" name="essay" rules={[{ required: true, message: "请输入作文内容" }]}>
            <Input.TextArea rows={8} placeholder="粘贴你的作文正文..." />
          </Form.Item>
          <Button type="primary" htmlType="submit" loading={loading}>开始批改并保存</Button>
        </Form>
      </Card>

      <Card
        title="批改记录"
        extra={
          <Space wrap>
            <Select
              allowClear
              placeholder="大作文/小作文"
              value={categoryFilter}
              onChange={(value) => {
                setCategoryFilter(value);
                setTypeFilter(undefined);
              }}
              options={taskCategories.map((item) => ({ value: item, label: item }))}
              style={{ width: 150 }}
            />
            <Select
              allowClear
              placeholder="具体类型"
              value={typeFilter}
              onChange={setTypeFilter}
              options={filterQuestionOptions.map((item) => ({ value: item, label: item }))}
              style={{ width: 180 }}
            />
            <DatePicker
              allowClear
              placeholder="按日期筛选"
              value={selectedDate}
              onChange={setSelectedDate}
              disabledDate={(current) => !availableDateSet.has(current.format("YYYY-MM-DD"))}
              cellRender={renderDateCell}
            />
          </Space>
        }
      >
        <Table
          rowKey="id"
          columns={columns}
          dataSource={filteredRecords}
          pagination={{ pageSize: 8 }}
          onRow={(record) => ({ onClick: () => setSelected(record) })}
          locale={{ emptyText: "暂无批改记录" }}
        />
      </Card>

      <Modal title="批改详情" open={!!selected} onCancel={() => setSelected(undefined)} footer={null} width={920}>
        {selected && (
          <Space direction="vertical" size="middle" className="page">
            <Space>
              <Statistic title="预估分" value={selected.estimated_band ?? "-"} />
              <Tag color={selected.task_category === "大作文" ? "purple" : "cyan"}>{selected.task_category}</Tag>
              <Tag color="blue">{selected.question_type}</Tag>
              <Tag>{selected.task_type}</Tag>
            </Space>
            <section>
              <Typography.Title level={5}>官方要求检查</Typography.Title>
              {(() => {
                const requirement = taskRequirement(selected.task_type);
                const words = countWords(selected.essay);
                const wordEnough = words >= requirement.minWords;
                return (
                  <Space direction="vertical" size="small" className="page">
                    <Typography.Text>
                      字数要求：至少 {requirement.minWords} 词；当前约 {words} 词；
                      {wordEnough ? "已达到最低字数。" : `未达标，少 ${requirement.minWords - words} 词。`}
                    </Typography.Text>
                    <Typography.Text>
                      建议用时：{requirement.recommendedMinutes} 分钟；首项评分标准：{requirement.firstCriterion}。
                    </Typography.Text>
                    {!wordEnough && (
                      <Typography.Text type="danger">
                        原因通常在于主体段解释链不够完整：观点后缺少进一步解释、具体例子或结果分析，导致任务回应和段落发展不足。
                      </Typography.Text>
                    )}
                  </Space>
                );
              })()}
            </section>
            <section>
              <Typography.Title level={5}>作文题目</Typography.Title>
              <Typography.Paragraph>{selected.prompt}</Typography.Paragraph>
            </section>
            {selected.image_url && (
              <section>
                <Typography.Title level={5}>题目/图表图片附件</Typography.Title>
                <Image className="writingImage" src={`${clientBaseUrl()}${selected.image_url}`} alt="写作题目图片附件" />
              </section>
            )}
            <section>
              <Typography.Title level={5}>我的作文</Typography.Title>
              <Typography.Paragraph className="essayPreview">{selected.essay}</Typography.Paragraph>
            </section>
            <section>
              <Typography.Title level={5}>四项评价</Typography.Title>
              <Typography.Paragraph>任务回应 / 完成情况：{selected.task_response}</Typography.Paragraph>
              <Typography.Paragraph>连贯衔接：{selected.coherence_cohesion}</Typography.Paragraph>
              <Typography.Paragraph>词汇资源：{selected.lexical_resource}</Typography.Paragraph>
              <Typography.Paragraph>语法准确：{selected.grammar_range_accuracy}</Typography.Paragraph>
            </section>
            <section>
              <Typography.Title level={5}>可以提升的部分</Typography.Title>
              <Typography.Paragraph className="essayPreview">{selected.issues}</Typography.Paragraph>
              <Typography.Paragraph className="essayPreview">{selected.improvement_plan}</Typography.Paragraph>
            </section>
            {selected.rewrite_sample && (
              <section>
                <Typography.Title level={5}>示范改写</Typography.Title>
                <Typography.Paragraph className="essayPreview">{selected.rewrite_sample}</Typography.Paragraph>
              </section>
            )}
          </Space>
        )}
      </Modal>
    </Space>
  );
}
