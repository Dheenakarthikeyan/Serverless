"""
Generates the AWS Serverless Guestbook & Visitor Counter architecture diagram.

Usage:
    python diagram.py

Requires:
    pip install diagrams
    Graphviz installed and on PATH (https://graphviz.org/download/)

Output:
    architecture.png in this directory (change outformat="svg" below for SVG).
"""

from diagrams import Cluster, Diagram, Edge
from diagrams.aws.compute import Lambda
from diagrams.aws.database import Dynamodb
from diagrams.aws.network import APIGateway, CloudFront, Route53
from diagrams.aws.security import CertificateManager
from diagrams.aws.storage import S3
from diagrams.onprem.client import Users

graph_attr = {
    "fontsize": "20",
    "bgcolor": "white",
    "pad": "0.5",
    "splines": "ortho",
}

node_attr = {
    "fontsize": "13",
}

with Diagram(
    "AWS Serverless Guestbook & Visitor Counter",
    filename="architecture",
    outformat="svg",
    show=False,
    direction="LR",
    graph_attr=graph_attr,
    node_attr=node_attr,
):
    browser = Users("Visitor\n(Browser)")

    with Cluster("AWS Cloud"):
        dns = Route53("Route 53\n(DNS)")

        with Cluster("us-east-1"):
            cf_cert = CertificateManager("ACM Cert\n(CloudFront)")

        with Cluster("ap-south-1 (Mumbai)"):
            api_cert = CertificateManager("ACM Cert\n(api.yourdomain.com)")

            cdn = CloudFront("CloudFront\n(OAC)")
            bucket = S3("S3 Bucket\n(private static site)")

            api = APIGateway("API Gateway\n(HTTP API)")

            with Cluster("Lambda functions (Python)"):
                fn_get_visitors = Lambda("get_visitor_count")
                fn_get_comments = Lambda("get_comments")
                fn_post_comment = Lambda("post_comment")
                fn_delete_comment = Lambda("delete_comment\n(admin-only)")

            with Cluster("DynamoDB"):
                tbl_visitors = Dynamodb("VisitorCounter")
                tbl_comments = Dynamodb("GuestbookComments")

            cf_cert >> Edge(style="dashed", color="gray") >> cdn
            api_cert >> Edge(style="dashed", color="gray") >> api

            cdn >> Edge(label="origin (OAC)") >> bucket

            api >> Edge(label="GET /visitors") >> fn_get_visitors
            api >> Edge(label="GET /comments") >> fn_get_comments
            api >> Edge(label="POST /comments") >> fn_post_comment
            api >> Edge(label="DELETE /comments/{id}") >> fn_delete_comment

            fn_get_visitors >> tbl_visitors
            fn_get_comments >> tbl_comments
            fn_post_comment >> tbl_comments
            fn_delete_comment >> tbl_comments

        dns >> Edge(label="yourdomain.com\n(A Alias)") >> cdn
        dns >> Edge(label="api.yourdomain.com\n(A Alias)") >> api

    browser >> Edge(label="HTTPS") >> dns
