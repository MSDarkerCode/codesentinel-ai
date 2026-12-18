function Note(props) {
  return <p dangerouslySetInnerHTML={{ __html: props.note.html }}></p>;
}
