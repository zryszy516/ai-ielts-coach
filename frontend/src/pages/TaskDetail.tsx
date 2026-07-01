import { Button, Card, Form, Input, InputNumber, Space, Tag, Typography, message } from "antd";
import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { client } from "../api/client";
import type { StudyTask } from "../types";
import { toDifficultyLabel, toModuleLabel } from "../utils/labels";

export function TaskDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [task, setTask] = useState<StudyTask>();
  const [feedback, setFeedback] = useState("");

  useEffect(() => {
    if (id) client.getTask(id).then(setTask);
  }, [id]);

  const complete = async (values: any) => {
    if (!task) return;
    const record = await client.completeTask(task.id, values);
    setFeedback(record.ai_feedback);
    message.success("任务已完成，学习记录已生成");
  };

  if (!task) return <Card loading />;

  return (
    <Space direction="vertical" size="large" className="page">
      <Button onClick={() => navigate("/tasks")}>返回任务列表</Button>
      <Card>
        <Typography.Title level={2}>{task.title}</Typography.Title>
        <Space wrap>
          <Tag color="blue">{toModuleLabel(task.module)}</Tag>
          <Tag>{toDifficultyLabel(task.difficulty)}</Tag>
          <Tag>{task.estimated_minutes} 分钟</Tag>
        </Space>
        <p>{task.description}</p>
        <Typography.Text type="secondary">推荐材料：{task.recommended_material}</Typography.Text>
      </Card>
      <Card title="完成记录">
        <Form layout="vertical" onFinish={complete} initialValues={{ actual_minutes: task.estimated_minutes, quality_score: 7 }}>
          <div className="formGrid">
            <Form.Item label="实际学习时间（分钟）" name="actual_minutes" rules={[{ required: true }]}>
              <InputNumber min={1} max={600} className="wide" />
            </Form.Item>
            <Form.Item label="正确率（%）" name="accuracy">
              <InputNumber min={0} max={100} className="wide" />
            </Form.Item>
            <Form.Item label="完成质量评分" name="quality_score">
              <InputNumber min={0} max={10} step={0.5} className="wide" />
            </Form.Item>
            <Form.Item label="错因标签" name="error_tags">
              <Input placeholder="定位证据、词汇、时间分配" />
            </Form.Item>
          </div>
          <Form.Item label="自我复盘" name="reflection">
            <Input.TextArea rows={3} />
          </Form.Item>
          <Form.Item label="遇到的问题" name="issues">
            <Input.TextArea rows={3} />
          </Form.Item>
          <Button type="primary" htmlType="submit">提交完成记录</Button>
        </Form>
      </Card>
      {feedback && <Card title="AI 教练反馈"><p>{feedback}</p></Card>}
    </Space>
  );
}
