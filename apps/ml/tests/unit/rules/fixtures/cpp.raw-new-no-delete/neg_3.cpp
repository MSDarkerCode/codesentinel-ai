struct Node { Node *next; };

struct List {
    Node *head;
    void push()
    {
        head = new Node();
    }
};
