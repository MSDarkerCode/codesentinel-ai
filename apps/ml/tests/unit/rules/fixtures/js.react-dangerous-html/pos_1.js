function Post({ body }) {
  return <div dangerouslySetInnerHTML={{ __html: body }} />;
}
