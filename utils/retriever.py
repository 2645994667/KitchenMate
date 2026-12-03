# 只有 30 道菜，用 TF-IDF 已经够准了，没必要上向量数据库。
# 中文不切词的话字面匹配太死，所以用字符 n-gram（1~2 字）当特征。
#
# 向量接口留了个开关：USE_API_EMBED 打开就走 bge-m3，接口挂了自动退回 TF-IDF。

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from .llm import client
from .recipes import DOCS

USE_API_EMBED = False
EMB_MODEL = "BAAI/bge-m3"


def api_embed(texts, batch=16):
    vecs = []
    for i in range(0, len(texts), batch):
        r = client.embeddings.create(model=EMB_MODEL, input=texts[i:i + batch])
        vecs += [d.embedding for d in r.data]
    return np.array(vecs, dtype="float32")


class Retriever:
    def __init__(self, docs):
        self.docs = docs
        texts = [d["text"] for d in docs]
        self.backend = "tfidf"

        if USE_API_EMBED:
            try:
                self.mat = normalize(api_embed(texts))
                self.backend = "api-embed"
            except Exception as e:
                print("向量接口没通，退回 TF-IDF：", repr(e)[:100])

        if self.backend == "tfidf":
            self.tf = TfidfVectorizer(analyzer="char", ngram_range=(1, 2))
            self.mat = normalize(self.tf.fit_transform(texts))

    def search(self, query, k=3):
        k = min(k, len(self.docs))
        if self.backend == "tfidf":
            qv = normalize(self.tf.transform([query])).toarray().ravel()
        else:
            qv = normalize(api_embed([query]))[0]
        scores = np.asarray(self.mat @ qv).ravel()
        idx = np.argsort(-scores)[:k]
        return [(self.docs[i]["title"], float(scores[i])) for i in idx]


retriever = Retriever(DOCS)
