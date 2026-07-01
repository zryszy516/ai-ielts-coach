import { Button, Card, Empty, Space, Tag, Typography, message } from "antd";
import { Play, RotateCcw, SkipForward, SquareCheckBig } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { client } from "../api/client";
import type { StudyTask } from "../types";
import { toDifficultyLabel, toModuleLabel } from "../utils/labels";

const statusLabel: Record<StudyTask["status"], string> = {
  not_started: "未开始",
  in_progress: "进行中",
  completed: "已完成",
  skipped: "已跳过"
};

export function Tasks() {
  const [tasks, setTasks] = useState<StudyTask[]>([]);
  const [loading, setLoading] = useState(false);

  const load = () => client.getTasks().then(setTasks);

  useEffect(() => {
    load();
  }, []);

  const generate = async () => {
    setLoading(true);
    setTasks(await client.generateTasks());
    message.success("今日模板任务已生成");
    setLoading(false);
  };

  const update = async (task: StudyTask, status: StudyTask["status"]) => {
    await client.updateTaskStatus(task.id, status);
    await load();
  };

  return (
    <Space direction="vertical" size="large" className="page">
      <div className="pageTitleRow">
        <div>
          <Typography.Title level={2}>每日任务</Typography.Title>
          <Typography.Text type="secondary">任务只会从预设训练模板中生成，避免 AI 随意编造训练动作。</Typography.Text>
        </div>
        <Button type="primary" icon={<RotateCcw size={16} />} onClick={generate} loading={loading}>生成今日任务</Button>
      </div>
      {tasks.length === 0 ? <Empty description="暂无任务" /> : tasks.map((task) => (
        <Card key={task.id} className="taskCard">
          <div className="taskHeader">
            <div>
              <Typography.Title level={4}>{task.title}</Typography.Title>
              <Space wrap>
                <Tag color="blue">{toModuleLabel(task.module)}</Tag>
                <Tag>{toDifficultyLabel(task.difficulty)}</Tag>
                <Tag>{task.estimated_minutes} 分钟</Tag>
                <Tag color={task.status === "completed" ? "green" : "default"}>{statusLabel[task.status]}</Tag>
              </Space>
            </div>
            <Link to={`/tasks/${task.id}`}>查看详情</Link>
          </div>
          <p>{task.description}</p>
          <Typography.Text type="secondary">推荐材料：{task.recommended_material}</Typography.Text>
          <div className="actions">
            <Button icon={<Play size={16} />} onClick={() => update(task, "in_progress")}>开始</Button>
            <Button onClick={() => update(task, "not_started")}>暂停</Button>
            <Button icon={<SquareCheckBig size={16} />} type="primary" href={`/tasks/${task.id}`}>完成</Button>
            <Button icon={<SkipForward size={16} />} onClick={() => update(task, "skipped")}>跳过</Button>
          </div>
        </Card>
      ))}
    </Space>
  );
}
