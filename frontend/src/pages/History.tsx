import { Button, Card, DatePicker, Form, Input, InputNumber, Modal, Popconfirm, Select, Space, Table, Tag, Typography, message } from "antd";
import type { ColumnsType } from "antd/es/table";
import type { Dayjs } from "dayjs";
import type { ReactNode } from "react";
import { useEffect, useState } from "react";
import { client } from "../api/client";
import type { LearningLog } from "../types";
import { moduleLabel, toModuleLabel } from "../utils/labels";

const modules = ["Listening", "Reading", "Writing", "Speaking", "Vocabulary"];

export function History() {
  const [form] = Form.useForm();
  const [records, setRecords] = useState<LearningLog[]>([]);
  const [module, setModule] = useState<string>();
  const [selectedDate, setSelectedDate] = useState<Dayjs | null>(null);
  const [availableDates, setAvailableDates] = useState<string[]>([]);
  const [editing, setEditing] = useState<LearningLog>();

  const load = () => client.getLearningLogs({ module, log_date: selectedDate?.format("YYYY-MM-DD") }).then(setRecords);
  const loadDates = () => client.getLearningLogDates({ module }).then(setAvailableDates);

  useEffect(() => {
    load();
  }, [module, selectedDate]);

  useEffect(() => {
    loadDates();
  }, [module]);

  useEffect(() => {
    if (selectedDate && availableDates.length > 0 && !availableDates.includes(selectedDate.format("YYYY-MM-DD"))) {
      setSelectedDate(null);
    }
  }, [availableDates, selectedDate]);

  const edit = (record: LearningLog) => {
    setEditing(record);
    form.setFieldsValue(record);
  };

  const save = async (values: any) => {
    if (!editing) return;
    await client.updateLearningLog(editing.id, {
      ...editing,
      ...values,
      actual_minutes: values.actual_minutes ?? null,
      accuracy: values.accuracy ?? null,
      quality_score: values.quality_score ?? null
    });
    message.success("学习记录已更新");
    setEditing(undefined);
    await loadDates();
    await load();
  };

  const remove = async (record: LearningLog) => {
    await client.deleteLearningLog(record.id);
    message.success("学习记录已删除");
    await loadDates();
    await load();
  };

  const clearToday = async () => {
    const result = await client.deleteLearningLogs({ scope: "today", module });
    message.success(`已删除 ${result.deleted} 条今日学习记录`);
    await loadDates();
    await load();
  };

  const availableDateSet = new Set(availableDates);

  const renderDateCell = (current: Dayjs | string | number, info: { originNode: ReactNode; type: string }) => {
    if (info.type !== "date") return info.originNode;
    if (typeof current === "string" || typeof current === "number") return info.originNode;
    const enabled = availableDateSet.has(current.format("YYYY-MM-DD"));
    return <div className={enabled ? "recordDateCell available" : "recordDateCell unavailable"}>{current.date()}</div>;
  };

  const columns: ColumnsType<LearningLog> = [
    { title: "日期", dataIndex: "created_at", render: (value) => new Date(value).toLocaleDateString() },
    { title: "标题", dataIndex: "title" },
    { title: "模块", dataIndex: "module", render: (value) => <Tag color="blue">{toModuleLabel(value)}</Tag> },
    { title: "学习时长", dataIndex: "actual_minutes", render: (value) => (value == null ? "-" : `${value} 分钟`) },
    { title: "正确率", dataIndex: "accuracy", render: (value) => (value == null ? "-" : `${value}%`) },
    { title: "错因标签", dataIndex: "error_tags", render: (value) => value || "-" },
    { title: "AI 反馈", dataIndex: "ai_feedback", render: (value) => <span className="compactText">{value || "-"}</span> },
    {
      title: "操作",
      render: (_, record) => (
        <Space>
          <Button onClick={() => edit(record)}>编辑</Button>
          <Popconfirm title="确认删除这条学习记录？" onConfirm={() => remove(record)}>
            <Button danger>删除</Button>
          </Popconfirm>
        </Space>
      )
    }
  ];

  return (
    <Space direction="vertical" size="large" className="page">
      <div>
        <Typography.Title level={2}>学习记录</Typography.Title>
        <Typography.Text type="secondary">记录来自手动编辑或 AI 教练从你的口述中自动整理。</Typography.Text>
      </div>
      <Card>
        <Space wrap>
          <Select allowClear placeholder="选择模块" value={module} onChange={setModule} options={modules.map((item) => ({ value: item, label: moduleLabel[item] }))} />
          <DatePicker
            allowClear
            placeholder="选择记录日期"
            value={selectedDate}
            onChange={setSelectedDate}
            disabledDate={(current) => !availableDateSet.has(current.format("YYYY-MM-DD"))}
            cellRender={renderDateCell}
          />
          <Popconfirm title={module ? "确认删除今日该模块记录？" : "确认删除今日所有学习记录？"} onConfirm={clearToday}>
            <Button danger>清空今日记录</Button>
          </Popconfirm>
        </Space>
      </Card>
      <Table rowKey="id" columns={columns} dataSource={records} pagination={{ pageSize: 8 }} />

      <Modal title="编辑学习记录" open={!!editing} onCancel={() => setEditing(undefined)} onOk={() => form.submit()} width={760}>
        <Form layout="vertical" form={form} onFinish={save}>
          <div className="formGrid">
            <Form.Item label="标题" name="title" rules={[{ required: true }]}>
              <Input />
            </Form.Item>
            <Form.Item label="模块" name="module" rules={[{ required: true }]}>
              <Select options={modules.map((item) => ({ value: item, label: moduleLabel[item] }))} />
            </Form.Item>
            <Form.Item label="学习时长（分钟）" name="actual_minutes">
              <InputNumber min={1} max={600} className="wide" />
            </Form.Item>
            <Form.Item label="正确率（%）" name="accuracy">
              <InputNumber min={0} max={100} className="wide" />
            </Form.Item>
            <Form.Item label="完成质量评分" name="quality_score">
              <InputNumber min={0} max={10} step={0.5} className="wide" />
            </Form.Item>
            <Form.Item label="来源" name="source">
              <Input disabled />
            </Form.Item>
          </div>
          <Form.Item label="错因标签" name="error_tags">
            <Input placeholder="False/Not Given,同义替换,定位慢" />
          </Form.Item>
          <Form.Item label="自我复盘" name="reflection">
            <Input.TextArea rows={3} />
          </Form.Item>
          <Form.Item label="遇到的问题" name="issues">
            <Input.TextArea rows={3} />
          </Form.Item>
          <Form.Item label="原始口述" name="raw_note">
            <Input.TextArea rows={3} />
          </Form.Item>
          <Form.Item label="AI 反馈" name="ai_feedback">
            <Input.TextArea rows={3} />
          </Form.Item>
        </Form>
      </Modal>
    </Space>
  );
}
