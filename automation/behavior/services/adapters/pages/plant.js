export async function getServerSideProps({ query }) {
  return { props: { name: query.name } };
}
export default function Page({ name }) {
  return <main>{name}</main>;
}
