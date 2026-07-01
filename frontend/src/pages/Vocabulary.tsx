import { Button, Card, Col, Empty, Form, Input, InputNumber, Popconfirm, Row, Space, Statistic, Table, Tag, Typography, message } from "antd";
import type { ColumnsType } from "antd/es/table";
import { useEffect, useState } from "react";
import { client } from "../api/client";
import type { VocabularyItem, VocabularyLog, VocabularyOverview } from "../types";

export function Vocabulary() {
  const [countForm] = Form.useForm();
  const [wordForm] = Form.useForm();
  const [overview, setOverview] = useState<VocabularyOverview>();
  const [loading, setLoading] = useState(false);

  const load = () => client.getVocabularyOverview().then(setOverview);

  useEffect(() => {
    load();
  }, []);

  const recordCount = async (values: { word_count: number; note?: string }) => {
    setLoading(true);
    try {
      await client.addVocabularyLog(values);
      message.success("背词数量已记录");
      countForm.resetFields();
      await load();
    } finally {
      setLoading(false);
    }
  };

  const addWord = async (values: { word: string; source_note?: string }) => {
    setLoading(true);
    try {
      await client.addVocabularyItem(values);
      message.success("生词已加入展示");
      wordForm.resetFields();
      await load();
    } finally {
      setLoading(false);
    }
  };

  const masterWord = async (item: VocabularyItem) => {
    await client.masterVocabularyItem(item.id);
    message.success(`${item.word} 已标记为背熟`);
    await load();
  };

  const removeLog = async (log: VocabularyLog) => {
    const result = await client.deleteVocabularyLog(log.id);
    message.success(`已删除 ${result.deleted_words} 个背词记录`);
    await load();
  };

  const logColumns: ColumnsType<VocabularyLog> = [
    { title: "日期", dataIndex: "log_date" },
    { title: "背词数量", dataIndex: "word_count", render: (value) => `${value} 个` },
    { title: "备注", dataIndex: "note", render: (value) => <span className="compactText">{value || "-"}</span> },
    {
      title: "操作",
      width: 120,
      render: (_, record) => (
        <Popconfirm title={`确认删除 ${record.log_date} 的 ${record.word_count} 个背词记录？`} onConfirm={() => removeLog(record)}>
          <Button danger>删除</Button>
        </Popconfirm>
      )
    }
  ];

  return (
    <Space direction="vertical" size="large" className="page">
      <div>
        <Typography.Title level={2}>词汇记忆</Typography.Title>
        <Typography.Text type="secondary">背单词单独统计，不计入学习记录；AI 教练也可以帮你写入这里。</Typography.Text>
      </div>

      <Row gutter={[16, 16]}>
        <Col xs={24} lg={8}>
          <Card>
            <Statistic title="累计背词" value={overview?.total_words ?? 0} suffix="个" />
          </Card>
        </Col>
        <Col xs={24} lg={16}>
          <Card title="记录今天背词">
            <Form layout="inline" form={countForm} onFinish={recordCount}>
              <Form.Item name="word_count" rules={[{ required: true, message: "请输入数量" }]}>
                <InputNumber min={0} max={5000} placeholder="数量" />
              </Form.Item>
              <Form.Item name="note">
                <Input placeholder="备注，例如：核心词汇 Unit 3" style={{ width: 260 }} />
              </Form.Item>
              <Button type="primary" htmlType="submit" loading={loading}>记录</Button>
            </Form>
          </Card>
        </Col>
      </Row>

      <Card title="每日生词展示">
        {overview?.active_items.length ? (
          <Row gutter={[16, 16]}>
            {overview.active_items.map((item) => (
              <Col xs={24} md={12} xl={8} key={item.id}>
                <Card className="vocabCard" title={item.word} extra={<Tag color="green">展示中</Tag>}>
                  <Typography.Paragraph>{item.meaning}</Typography.Paragraph>
                  <Typography.Text type="secondary">{item.example}</Typography.Text>
                  <div className="actions">
                    <Button onClick={() => masterWord(item)}>已背熟</Button>
                  </div>
                </Card>
              </Col>
            ))}
          </Row>
        ) : (
          <Empty description="暂无展示生词，可以手动添加，或告诉 AI 教练哪个词不太会。" />
        )}
      </Card>

      <Card title="添加不熟的单词">
        <Form layout="inline" form={wordForm} onFinish={addWord}>
          <Form.Item name="word" rules={[{ required: true, message: "请输入英文单词" }]}>
            <Input placeholder="例如：coherent" />
          </Form.Item>
          <Form.Item name="source_note">
            <Input placeholder="为什么不熟 / 来自哪篇材料" style={{ width: 280 }} />
          </Form.Item>
          <Button type="primary" htmlType="submit" loading={loading}>加入生词卡</Button>
        </Form>
      </Card>

      <Card title="最近背词数量">
        <Table rowKey="id" columns={logColumns} dataSource={overview?.daily_logs ?? []} pagination={{ pageSize: 7 }} />
      </Card>
    </Space>
  );
}
