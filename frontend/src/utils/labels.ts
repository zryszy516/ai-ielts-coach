export const moduleLabel: Record<string, string> = {
  Listening: "听力",
  Reading: "阅读",
  Writing: "写作",
  Speaking: "口语",
  Vocabulary: "词汇"
};

export const toModuleLabel = (value: string) => moduleLabel[value] ?? value;

export const difficultyLabel: Record<string, string> = {
  Easy: "简单",
  Medium: "中等",
  Hard: "较难",
  简单: "简单",
  中等: "中等",
  较难: "较难"
};

export const toDifficultyLabel = (value: string) => difficultyLabel[value] ?? value;
